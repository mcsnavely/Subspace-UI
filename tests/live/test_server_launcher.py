import json
import shutil
import socket
from pathlib import Path

import pytest
from PyQt6 import QtCore, QtWidgets

from installer.core import InstallOptions, install, validate_java
from installer.runtime_manager import RuntimeManager
from installer.wizard import ServerLauncher
from tests.installer.conftest import payload, refresh_manifest
from tests.live.harness import discover_server_jar


def test_qt_launcher_configures_restarts_and_stops_an_installed_server(
        request, tmp_path, qtbot, monkeypatch, payload):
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
        launcher.client_button.click()
        assert clients == [installation]
        launcher.tabs.setCurrentIndex(1)
        launcher.property_fields["subspace.system.name"].setText("Live Launcher Station")
        launcher.save_settings_button.click()
        assert launcher.manager.read_properties()["subspace.system.name"] == "Live Launcher Station"

        launcher.tabs.setCurrentIndex(0)
        launcher.start_button.click()
        qtbot.waitUntil(lambda: launcher.worker is None, timeout=90_000)
        state, pid, managed = launcher.manager.status()
        assert (state, managed) == ("running", True)
        assert pid
        assert "ready" in launcher.status.text().lower()

        launcher.restart_button.click()
        qtbot.waitUntil(lambda: launcher.worker is None, timeout=90_000)
        restarted_state, restarted_pid, restarted_managed = launcher.manager.status()
        assert (restarted_state, restarted_managed) == ("running", True)
        assert restarted_pid and restarted_pid != pid

        launcher.stop_button.click()
        qtbot.waitUntil(lambda: launcher.worker is None, timeout=20_000)
        assert launcher.manager.status()[0] == "stopped"
        assert not (installation / "server.pid").exists()

        launcher.tabs.setCurrentIndex(4)
        recent_log = launcher.log_view.toPlainText().splitlines()
        assert recent_log and "No server log" not in "\n".join(recent_log)
        launcher.log_mode.setCurrentIndex(1)
        assert launcher.log_view.toPlainText().splitlines()[-500:] == recent_log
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
    monkeypatch.setattr(QtWidgets.QMessageBox, "question", lambda *args, **kwargs: QtWidgets.QMessageBox.StandardButton.Yes)
    launcher = ServerLauncher(home)
    qtbot.addWidget(launcher)
    launcher.show()
    try:
        launcher.create_database_button.click()
        qtbot.waitUntil(lambda: launcher.worker is None, timeout=90_000)
        assert "complete" in launcher.status.text().lower()
        assert database.is_file()

        launcher.load_database_button.click()
        qtbot.waitUntil(lambda: launcher.worker is None, timeout=90_000)
        assert "complete" in launcher.status.text().lower()
        manager = RuntimeManager(home)
        assert manager.users()
        assert manager.roles()

        def edit(button, fields):
            errors = []

            def submit():
                dialog = QtWidgets.QApplication.activeModalWidget()
                try:
                    assert isinstance(dialog, QtWidgets.QDialog)
                    for field, value in fields.items():
                        getattr(dialog, field).setText(value)
                    buttons = dialog.findChild(QtWidgets.QDialogButtonBox)
                    buttons.button(QtWidgets.QDialogButtonBox.StandardButton.Save).click()
                    assert not dialog.isVisible(), dialog.error.text()
                except (AssertionError, AttributeError) as error:
                    errors.append(error)
                    if dialog is not None:
                        dialog.reject()

            QtCore.QTimer.singleShot(0, submit)
            button.click()
            if errors:
                raise errors[0]
            qtbot.waitUntil(lambda: launcher.worker is None, timeout=20_000)

        def select(table, value):
            item, = table.findItems(value, QtCore.Qt.MatchFlag.MatchExactly)
            table.setCurrentItem(item)

        launcher.tabs.setCurrentIndex(2)
        edit(launcher.add_user_button, {"first_name": "Live", "last_name": "Operator", "password": "test-password"})
        select(launcher.users_table, "Live Operator")
        edit(launcher.edit_user_button, {"last_name": "Updated"})
        select(launcher.users_table, "Live Updated")
        launcher.delete_user_button.click()
        qtbot.waitUntil(lambda: launcher.worker is None, timeout=20_000)
        assert not launcher.users_table.findItems("Live Updated", QtCore.Qt.MatchFlag.MatchExactly)

        launcher.tabs.setCurrentIndex(3)
        edit(launcher.add_role_button, {"name": "Live role"})
        select(launcher.roles_table, "Live role")
        edit(launcher.edit_role_button, {"name": "Updated role"})
        select(launcher.roles_table, "Updated role")
        launcher.delete_role_button.click()
        qtbot.waitUntil(lambda: launcher.worker is None, timeout=20_000)
        assert not launcher.roles_table.findItems("Updated role", QtCore.Qt.MatchFlag.MatchExactly)
    finally:
        launcher.close()
