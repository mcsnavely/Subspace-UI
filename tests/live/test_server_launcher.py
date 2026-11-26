import json
import shutil
import socket
from pathlib import Path

import pytest

from installer.core import InstallOptions, install, validate_java
from installer.runtime_manager import RuntimeManager
from installer.wizard import ServerLauncher
from tests.installer.conftest import payload, refresh_manifest
from tests.live.harness import discover_server_jar


def test_qt_launcher_starts_and_stops_an_installed_server(request, tmp_path, qtbot, monkeypatch, payload):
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
    from installer import core, wizard
    monkeypatch.setattr(core, "validate_java", validate_java)
    installation = install(
        payload,
        InstallOptions(
            tmp_path / "Qt Managed SubSpace", 1000, "Qt", "Admin", "live-password", port,
            {
                "email.smtp.host": "smtp.example.invalid",
                "email.smtp.port": "587",
                "email.smtp.username": "launcher-test@example.invalid",
                "email.smtp.password": "launcher-test-password",
            }),
        lambda *_: None,
    )
    clients = []
    monkeypatch.setattr(wizard, "start_client", lambda directory: clients.append(directory))
    launcher = ServerLauncher(installation)
    qtbot.addWidget(launcher)
    launcher.show()

    try:
        launcher.client()
        assert clients == [installation]
        launcher.start()
        qtbot.waitUntil(lambda: launcher.worker is None, timeout=90_000)
        state, pid, managed = launcher.manager.status()
        assert (state, managed) == ("running", True)
        assert pid
        assert "ready" in launcher.status.text().lower()

        launcher.stop()
        qtbot.waitUntil(lambda: launcher.worker is None, timeout=20_000)
        assert launcher.manager.status()[0] == "stopped"
        assert not (installation / "server.pid").exists()
    finally:
        if launcher.manager.status()[0] == "running":
            launcher.manager.stop()
        launcher.close()


def test_qt_launcher_creates_and_loads_a_fresh_database(request, tmp_path, qtbot, monkeypatch):
    jar_option = request.config.getoption("--live-server-jar")
    project_option = request.config.getoption("--live-server-project")
    if not jar_option and not project_option:
        raise pytest.UsageError("--live requires --live-server-project or --live-server-jar")
    jar = Path(jar_option) if jar_option else discover_server_jar(Path(project_option))
    home = tmp_path / "Database Management"
    home.mkdir()
    shutil.copyfile(jar, home / "server.jar")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    database = home / "subspace_db.sqlite"
    (home / "installation.json").write_text(json.dumps({
        "java": str(validate_java()),
        "spring": {
            "server.port": port,
            "spring.datasource.url": f"jdbc:sqlite:{database}",
            "email.smtp.host": "smtp.example.invalid",
            "email.smtp.port": "587",
            "email.smtp.username": "launcher-test@example.invalid",
            "email.smtp.password": "launcher-test-password",
        },
    }))
    from PyQt5 import QtWidgets
    monkeypatch.setattr(QtWidgets.QMessageBox, "question", lambda *args, **kwargs: QtWidgets.QMessageBox.Yes)
    launcher = ServerLauncher(home)
    qtbot.addWidget(launcher)
    try:
        launcher.database_command("--create-db")
        qtbot.waitUntil(lambda: launcher.worker is None, timeout=90_000)
        assert "complete" in launcher.status.text().lower()
        assert database.is_file()

        launcher.database_command("--load-db")
        qtbot.waitUntil(lambda: launcher.worker is None, timeout=90_000)
        assert "complete" in launcher.status.text().lower()
        manager = RuntimeManager(home)
        assert manager.users()
        assert manager.roles()
    finally:
        launcher.close()
