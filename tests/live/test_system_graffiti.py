# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from contextlib import ExitStack
import base64
import importlib
import json
from pathlib import Path
import sqlite3
import subprocess

import pytest

from tests.live.test_plugins import new_clients


@pytest.fixture
def live_database_seed():
    def seed(database, users):
        with sqlite3.connect(database) as connection:
            roles_id = connection.execute("SELECT id FROM PropertyGroup WHERE name='roles'").fetchone()[0]
            for number in (1, 2):
                role = {"name": "Graffiti user " + str(number), "enabled": True, "superAdmin": False,
                        "connectRemotely": True, "allPlugins": True,
                        "viewMessages": number == 1, "postMessages": number == 1, "accessiblePluginIds": []}
                role_id = connection.execute("INSERT INTO Property(groupId,name,value) VALUES(?,?,?)",
                                            (roles_id, role["name"], encode(role))).lastrowid
                user_id = users[number]["user_id"]
                value = connection.execute("SELECT value FROM Property WHERE id=?", (user_id,)).fetchone()[0]
                user = json.loads(base64.b64decode(value))
                user["assignedRoleIds"] = [str(role_id)]
                connection.execute("UPDATE Property SET value=? WHERE id=?", (encode(user), user_id))
    return seed


def encode(value):
    return base64.b64encode(json.dumps(value).encode()).decode()


def legacy_action_permissions(manifest):
    legacy = json.loads(json.dumps(manifest))
    legacy["actions"] = {
        action: "postMessages" if action == "ADD" else "viewMessages"
        for action in legacy["actions"]
    }
    return legacy


@pytest.fixture(params=("distribution", "source"))
def graffiti_bundle(request, tmp_path):
    builder = importlib.import_module("examples.system-graffiti.build")
    if request.param == "distribution":
        manifest = json.loads((builder.EXAMPLE / "plugin.json").read_text(encoding="utf-8"))
        return builder.EXAMPLE / "dist" / f"system-graffiti-{manifest['version']}.zip"

    option = request.config.getoption("--live-server-project")
    if not option:
        raise pytest.UsageError("System Graffiti requires --live-server-project to build the example.")
    project = Path(option).expanduser().resolve()
    subprocess.run([str(project / "gradlew"), "systemGraffitiPluginJar", "--console=plain"],
                   cwd=project, check=True, timeout=300, capture_output=True)
    return builder.build(project / "build/plugin-fixtures/system-graffiti-plugin.jar", tmp_path / "system-graffiti.zip")


def test_system_graffiti_shared_ansi_wall_search_permissions_and_restart(graffiti_bundle, live_cluster, request):
    cluster = live_cluster
    admin, peer, reader = cluster.clients
    admin.command("plugins_install", path=str(graffiti_bundle))
    for client in (peer, reader):
        client.command("plugins_seed_client_module", path=str(graffiti_bundle))
    for client in cluster.clients:
        client.close()
    cluster.server.close()
    cluster.server.start()
    directory = cluster.directory / "graffiti-users"
    directory.mkdir()
    entries = [
        {"name": "Star Harbor", "site": "https://star.example.com", "ip": "192.0.2.10",
         "port": 1776, "description": "A friendly chat and games system"},
        {"name": "Neon Alley", "site": "subspace://[2001:db8::1]:2888", "ip": "2001:db8::1",
         "port": 2888, "description": "Artists and late night conversations"},
    ]
    with ExitStack() as cleanup:
        clients = new_clients(cluster, request, directory, cleanup)
        empty = clients[0].command("plugins_graffiti")
        assert empty["entries"] == []
        assert "SYSTEM GRAFFITI" in empty["text"]
        for client, entry in zip(clients[:2], entries):
            saved = client.command("plugins_graffiti", operation="add", entry=entry)
            assert any(item["name"] == entry["name"] for item in saved["entries"])
        listed = clients[2].command("plugins_graffiti")
        assert [item["name"] for item in listed["entries"]] == ["Neon Alley", "Star Harbor"]
        assert listed["contained"] and listed["ansi"]
        assert "#ff5555" in listed["colors"] and "#55ffff" in listed["colors"]
        assert "|##|" in listed["text"] and "\x1b" not in listed["text"]
        searched = clients[1].command("plugins_graffiti", operation="search", query="FRIENDLY")
        assert [item["name"] for item in searched["entries"]] == ["Star Harbor"]
        assert clients[1].command("plugins_graffiti", operation="search", query="no-match")["entries"] == []
        assert clients[2].command("plugins_graffiti")["entries"] == listed["entries"]
        added_without_action_permissions = clients[2].command(
            "plugins_graffiti", operation="add",
            entry={**entries[0], "name": "Allowed by plugin grant"})
        assert len(added_without_action_permissions["entries"]) == 3
        assert len(clients[2].command("plugins_graffiti")["entries"]) == 3
        assert listed["entries"][0]["addedBy"] == cluster.users[1]["user_id"]
    cluster.server.close()
    with sqlite3.connect(cluster.directory / "subspace_db.sqlite") as connection:
        row = connection.execute(
            "SELECT manifest FROM ExternalPlugin WHERE pluginKey='subspace.system-graffiti'").fetchone()
        assert row
        legacy_manifest = legacy_action_permissions(json.loads(row[0]))
        connection.execute("UPDATE ExternalPlugin SET manifest=? WHERE pluginKey='subspace.system-graffiti'",
                           (json.dumps(legacy_manifest),))
    legacy_json = json.dumps(legacy_manifest)
    (cluster.directory / "plugins/subspace.system-graffiti/plugin.json").write_text(legacy_json)
    for number in (1, 2, 3):
        plugin_manifest = (cluster.directory / f"client-{number}/plugin-modules"
                           / "subspace.system-graffiti/plugin.json")
        plugin_manifest.write_text(legacy_json)
    cluster.server.start()
    directory = cluster.directory / "graffiti-restarted"
    directory.mkdir()
    with ExitStack() as cleanup:
        clients = new_clients(cluster, request, directory, cleanup)
        persisted = clients[1].command("plugins_graffiti")
        assert [item["name"] for item in persisted["entries"]] == [
            "Allowed by plugin grant", "Neon Alley", "Star Harbor"]
        assert (cluster.directory / "plugins-data/subspace.system-graffiti/graffiti.sqlite").is_file()
