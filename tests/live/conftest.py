from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
import subprocess

import pytest

from tests.live.harness import LiveClient, LiveServer, discover_server_jar, seed_database


def pytest_addoption(parser):
    group = parser.getgroup("live SubSpace")
    group.addoption("--live", action="store_true", help="Run isolated real-server / Qt-client tests")
    group.addoption("--live-server-project", help="Path to the SubSpace-Server Gradle project")
    group.addoption("--live-server-jar", help="Use a specific executable server jar")
    group.addoption("--live-build", action="store_true", help="Build the backend bootJar first")
    group.addoption("--live-visible", action="store_true", help="Show the automated Qt windows")
    group.addoption("--live-no-encryption", action="store_true", help="Test unencrypted transport")


def pytest_collection_modifyitems(config, items):
    if not config.getoption("--live"):
        for item in items:
            if Path(__file__).parent in Path(item.path).parents:
                item.add_marker(pytest.mark.skip(reason="Opt in with --live"))


@dataclass
class LiveCluster:
    clients: list
    users: list
    server: LiveServer
    directory: Path


@pytest.fixture
def live_database_seed():
    return lambda database, users: None


@pytest.fixture
def live_message_poll_interval():
    return 300


@pytest.fixture
def live_chat_room_retention_days():
    return None


@pytest.fixture
def live_server_jar(request):
    options = request.config
    project_option = options.getoption("--live-server-project")
    jar_option = options.getoption("--live-server-jar")
    if not project_option and not jar_option:
        raise pytest.UsageError("--live requires --live-server-project or --live-server-jar")
    project = Path(project_option).expanduser().resolve() if project_option else None
    if options.getoption("--live-build"):
        if project is None:
            raise pytest.UsageError("--live-build requires --live-server-project")
        subprocess.run([str(project / "gradlew"), "bootJar"], cwd=project, check=True, timeout=300)
    jar = Path(jar_option).expanduser().resolve() if jar_option else discover_server_jar(project)
    return jar


@pytest.fixture
def live_cluster(request, tmp_path, live_database_seed, live_message_poll_interval,
                 live_chat_room_retention_days, live_server_jar):
    options = request.config
    jar = live_server_jar
    users = seed_database(jar, tmp_path / "subspace_db.sqlite")
    live_database_seed(tmp_path / "subspace_db.sqlite", users)
    encrypted = not options.getoption("--live-no-encryption")
    server = LiveServer(jar, tmp_path, encrypted)
    print(f"\nLive run logs, screenshots, and isolated database: {tmp_path}", flush=True)
    with ExitStack() as cleanup:
        cleanup.callback(server.close)
        server.start()
        clients = []
        for number, user in enumerate(users, 1):
            config = {
                **user, "host": "127.0.0.1", "port": server.port, "use_encryption": encrypted,
                "system_status_refresh_interval_seconds": 1, "color_scheme": "light",
                "message_poll_interval_seconds": live_message_poll_interval,
                "plugin_path": str(tmp_path / f"client-{number}" / "plugin-modules"),
            }
            if live_chat_room_retention_days is not None:
                config["chat_room_retention_days"] = live_chat_room_retention_days
            client = LiveClient(config, tmp_path / f"client-{number}",
                                options.getoption("--live-visible"))
            cleanup.callback(client.close)
            clients.append(client)
        cluster = LiveCluster(clients, users, server, tmp_path)
        try:
            # All processes are launched before waiting for any login.
            ready_clients = [client.ready() for client in clients]
            assert all(client["connected"] is True for client in ready_clients)
            assert len({client["pid"] for client in ready_clients}) == len(clients)
            assert [client["user_id"] for client in ready_clients] == [
                user["user_id"] for user in users]
            yield cluster
        finally:
            for client in clients:
                if client.process.is_alive():
                    try:
                        client.command("screenshot")
                    except (EOFError, BrokenPipeError, RuntimeError, TimeoutError) as error:
                        print(f"Screenshot failed for {client.directory}: {error}", flush=True)
    assert all(not client.process.is_alive() for client in clients)
    assert server.process.poll() is not None
