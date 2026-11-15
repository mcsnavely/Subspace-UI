from contextlib import ExitStack
from pathlib import Path
import base64
import json
import sqlite3
import subprocess

import pytest

from plugins.bundle import build_bundle
from tests.live.harness import LiveClient


def encode(value):
    return base64.b64encode(json.dumps(value).encode()).decode()


def available_actions(client):
    return {(entry["componentName"], entry["targetAction"])
            for entry in client.command("available_services")}


@pytest.fixture
def live_database_seed(request):
    def seed(database, users):
        if "permissions" not in request.node.name:
            return
        with sqlite3.connect(database) as connection:
            groups = dict(connection.execute("SELECT name, id FROM PropertyGroup"))
            admin_role_id, value = connection.execute(
                "SELECT id,value FROM Property WHERE name='SuperAdminRole' AND groupId=?",
                (groups["roles"],)).fetchone()
            admin_role = json.loads(base64.b64decode(value))
            for field, value in admin_role.items():
                if isinstance(value, bool) and field not in ("enabled", "superAdmin"):
                    admin_role[field] = False
            admin_role["accessiblePluginIds"] = []
            connection.execute(
                "UPDATE Property SET value=? WHERE id=?", (encode(admin_role), admin_role_id))
            for number in (1, 2):
                role = {"name": f"plugin-user-{number}", "enabled": True,
                        "superAdmin": False, "connectRemotely": True,
                        "allPlugins": False, "accessiblePluginIds": []}
                role_id = connection.execute(
                    "INSERT INTO Property(groupId,name,value) VALUES (?,?,?)",
                    (groups["roles"], role["name"], encode(role))).lastrowid
                user_id = users[number]["user_id"]
                user = json.loads(base64.b64decode(connection.execute(
                    "SELECT value FROM Property WHERE id=?", (user_id,)).fetchone()[0]))
                user["assignedRoleIds"] = [str(role_id)]
                connection.execute("UPDATE Property SET value=? WHERE id=?", (encode(user), user_id))
    return seed


@pytest.fixture
def echo_bundle(request, tmp_path):
    project_option = request.config.getoption("--live-server-project")
    if not project_option:
        raise pytest.UsageError("Live plugin tests require --live-server-project to build the Java example.")
    project = Path(project_option).expanduser().resolve()
    subprocess.run([str(project / "gradlew"), "echoPluginJar", "--console=plain"],
                   cwd=project, check=True, timeout=300, capture_output=True)
    example = Path(__file__).resolve().parents[2] / "examples" / "plugins" / "echo"
    return build_bundle(example / "plugin.json", project / "build/plugin-fixtures/echo-plugin.jar",
                        example / "client", tmp_path / "echo.zip")


def new_clients(cluster, request, directory, cleanup):
    clients = []
    for number, user in enumerate(cluster.users, 1):
        config = {
            **user, "host": "127.0.0.1", "port": cluster.server.port,
            "use_encryption": cluster.server.encrypted,
            "system_status_refresh_interval_seconds": 1, "color_scheme": "light",
            "plugin_path": str(cluster.directory / f"client-{number}" / "plugin-modules"),
        }
        client = LiveClient(config, directory / f"client-{number}",
                            request.config.getoption("--live-visible"))
        cleanup.callback(client.close)
        clients.append(client)
    for client in clients:
        assert client.ready()["connected"]
    return clients


def test_plugin_dual_install_startup_discovery_mediator_ui_and_uninstall(echo_bundle, live_cluster, request):
    cluster = live_cluster
    admin, peer, _ = cluster.clients
    installed = admin.command("plugins_install", path=str(echo_bundle))
    assert "Restart" in installed["status"]
    listed = admin.command("plugins_request", method="GET_PLUGINS")
    assert not listed["error"]
    descriptor = next(item for item in listed["result"] if item["key"] == "example.echo")
    assert not descriptor["active"]
    assert descriptor["restartRequired"]
    assert descriptor["server"]["component"] == "EchoPluginComponent"
    assert ("EchoPluginComponent", "ECHO") not in available_actions(admin)
    assert (cluster.directory / "client-1/plugin-modules/example.echo/client/echo.py").is_file()
    peer.command("plugins_client_install", path=str(echo_bundle))
    for client in cluster.clients:
        client.close()
    cluster.server.close()
    cluster.server.start()
    restarted_directory = cluster.directory / "restarted"
    restarted_directory.mkdir()
    with ExitStack() as cleanup:
        clients = new_clients(cluster, request, restarted_directory, cleanup)
        assert (cluster.directory / "plugins/example.echo/plugin.jar").is_file()
        assert (cluster.directory / "client-1/plugin-modules/example.echo/client/echo.py").is_file()
        assert (cluster.directory / "client-2/plugin-modules/example.echo/client/echo.py").is_file()
        for client in clients[:2]:
            assert ("EchoPluginComponent", "ECHO") in available_actions(client)
            loaded = client.command("plugins_list")
            assert len(loaded["descriptors"]) == 1
            assert loaded["selection_index"] == 0
            assert loaded["descriptors"][0]["active"]
            echoed = client.command("plugins_echo", text="Hello from the contained plugin")
            assert echoed == {"text": "Hello from the contained plugin", "contained": True}
        private_database = cluster.directory / "plugins-data/example.echo/test-private.sqlite"
        private_database.parent.mkdir(parents=True, exist_ok=True)
        private_database.write_bytes(b"plugin-owned database fixture")
        missing = clients[2].command("plugins_list", select_first=True)
        assert "unavailable" in missing["status"]
        removed = clients[0].command("plugins_uninstall", key="example.echo")
        assert removed["restartRequired"]
        assert not (cluster.directory / "client-1/plugin-modules/example.echo").exists()
        listed = clients[0].command("plugins_request", method="GET_PLUGINS")
        assert next(item for item in listed["result"] if item["key"] == "example.echo")["pendingRemoval"]
        assert private_database.exists()
    cluster.server.close()
    cluster.server.start()
    final_directory = cluster.directory / "removed"
    final_directory.mkdir()
    with ExitStack() as cleanup:
        clients = new_clients(cluster, request, final_directory, cleanup)
        assert ("EchoPluginComponent", "ECHO") not in available_actions(clients[0])
        assert clients[0].command("plugins_list")["descriptors"] == []
        assert not (cluster.directory / "plugins/example.echo").exists()
        assert not (cluster.directory / "plugins-data/example.echo").exists()
        with sqlite3.connect(cluster.directory / "subspace_db.sqlite") as connection:
            assert connection.execute("SELECT COUNT(*) FROM ExternalPlugin").fetchone()[0] == 0


def test_plugin_role_allowlist_and_admin_management_permissions(echo_bundle, live_cluster, request):
    cluster = live_cluster
    admin, peer, denied = cluster.clients
    admin.command("plugins_install", path=str(echo_bundle))
    descriptor = admin.command("plugins_request", method="GET_PLUGINS")["result"][0]
    unknown_management = admin.command(
        "plugins_request", component="PluginComponent", method="UNKNOWN", payload={})
    assert unknown_management["error"] == "ValueError: Unknown plugin action"
    for client in (peer, denied):
        assert client.command("plugins_request", method="GET_PLUGINS")["result"] == []
        attempted = client.command("plugins_request", method="BEGIN_INSTALL", payload={
            "key": "denied.install", "totalSize": 1, "sha256": "0" * 64})
        assert "not authorized" in attempted["error"].lower()
        cleanup = client.command("plugins_request", method="DISCARD_PLUGIN_UPLOADS",
                                 payload={"key": "recovery.install"})
        assert "not authorized" in cleanup["error"].lower()
    payload = {"key": "recovery.install", "totalSize": 1, "sha256": "0" * 64}
    pending = admin.command("plugins_request", method="BEGIN_INSTALL", payload=payload)
    assert not pending["error"]
    blocked = admin.command("plugins_request", method="BEGIN_INSTALL", payload=payload)
    assert "upload is already in progress" in blocked["error"]
    discarded = admin.command("plugins_request", method="DISCARD_PLUGIN_UPLOADS",
                              payload={"key": payload["key"]})
    assert discarded["result"] == {"discarded": 1}
    retried = admin.command("plugins_request", method="BEGIN_INSTALL", payload=payload)
    assert not retried["error"]
    admin.command("plugins_request", method="CANCEL_INSTALL",
                  payload={"transferId": retried["result"]["transferId"]})
    peer.command("plugins_client_install", path=str(echo_bundle))
    with sqlite3.connect(cluster.directory / "subspace_db.sqlite") as connection:
        role_id, value = connection.execute("SELECT id,value FROM Property WHERE name='plugin-user-1'").fetchone()
        role = json.loads(base64.b64decode(value))
        role["accessiblePluginIds"] = [str(descriptor["id"])]
        connection.execute("UPDATE Property SET value=? WHERE id=?", (encode(role), role_id))
    for client in cluster.clients:
        client.close()
    cluster.server.close()
    cluster.server.start()
    directory = cluster.directory / "permissions-restarted"
    directory.mkdir()
    with ExitStack() as cleanup:
        clients = new_clients(cluster, request, directory, cleanup)
        assert ("EchoPluginComponent", "ECHO") in available_actions(clients[1])
        assert ("EchoPluginComponent", "ECHO") not in available_actions(clients[2])
        assert ("PluginComponent", "BEGIN_INSTALL") not in available_actions(clients[1])
        assert clients[0].command("plugins_echo", text="Super admin without permission flags")["text"] == (
            "Super admin without permission flags")
        for client, expected_error in (
                (clients[0], "unknown echo action"), (clients[1], "not authorized")):
            unknown_action = client.command("plugins_request", component="EchoPluginComponent",
                                            method="UNKNOWN", payload={})
            assert expected_error in unknown_action["error"].lower()
        assert clients[1].command("plugins_echo", text="Allowed by plugin ID")["text"] == "Allowed by plugin ID"
        assert clients[2].command("plugins_list")["descriptors"] == []
        denied_echo = clients[2].command("plugins_request", component="EchoPluginComponent",
                                        method="ECHO", payload={"text": "not allowed"})
        assert "not authorized" in denied_echo["error"].lower()
