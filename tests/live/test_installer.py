from pathlib import Path
import secrets
import shutil
import socket
import sqlite3

import pytest

from config import load_config
from installer.core import InstallOptions, install, validate_java
from installer.launch import start_server
from tests.installer.conftest import payload, refresh_manifest
from tests.live.harness import LiveClient, discover_server_jar, stop_process


def test_installed_database_authenticates_only_chosen_super_admin(request, tmp_path, payload, monkeypatch):
    jar_option = request.config.getoption("--live-server-jar")
    project_option = request.config.getoption("--live-server-project")
    if not jar_option and not project_option:
        raise pytest.UsageError("--live requires --live-server-project or --live-server-jar")
    jar = Path(jar_option) if jar_option else discover_server_jar(Path(project_option))
    shutil.copyfile(jar, payload / "server.jar")
    refresh_manifest(payload)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    options = InstallOptions(tmp_path / "Fresh SubSpace", 1000, "Installer", "Admin",
                             secrets.token_urlsafe(24), port)
    # Validate real Java here: the ordinary payload fixture stubs only this check.
    from installer import core
    monkeypatch.setattr(core, "validate_java", validate_java)
    directory = install(payload, options, lambda *args: None)
    settings = load_config(directory / "application.properties")
    assert (directory / "SubSpace-theme-builder").is_file()
    assert (directory / "color_scheme").is_dir()
    with sqlite3.connect(directory / "subspace_db.sqlite") as database:
        groups = dict(database.execute("SELECT name, id FROM PropertyGroup"))
        assert database.execute("SELECT id FROM Property WHERE groupId = ?",
                                (groups["users"],)).fetchall() == [(1000,)]
        role_count = database.execute("SELECT COUNT(*) FROM Property WHERE groupId = ?",
                                     (groups["roles"],)).fetchone()[0]
        assert role_count >= 1
    server = start_server(directory, lambda *args: None)
    client = None
    try:
        client = LiveClient({
            "host": settings.host, "port": settings.port, "use_encryption": settings.use_encryption,
            "user_id": settings.user_id, "user_name": settings.user_name, "password": settings.password,
            "system_status_refresh_interval_seconds": 1, "color_scheme": settings.color_scheme,
            "plugin_path": settings.plugin_path,
        }, tmp_path / "client", False)
        assert client.ready()["connected"]
        result = client.command("compact_database")
        assert result["success"] is True  # Maintenance is hard-gated to super administrators.
    finally:
        if client is not None:
            client.close()
        stop_process(server)
    assert server.poll() is not None
