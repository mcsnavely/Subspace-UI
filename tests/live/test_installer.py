from dataclasses import replace
from pathlib import Path
import secrets
import shutil
import socket
import sqlite3
import zipfile

import pytest
from PyQt6 import QtCore, QtWidgets

from config import load_config
from installer.core import InstallOptions, install, validate_java
from installer.launch import start_server
from installer.server_properties import PROPERTY_DEFAULTS
from installer.wizard import InstallerWizard
from tests.installer.conftest import payload, refresh_manifest
from tests.live.harness import LiveClient, discover_server_jar, stop_process


def start_upgrade_wizard(qtbot, payload, options):
    wizard = InstallerWizard(payload)
    qtbot.addWidget(wizard)
    wizard.show()
    qtbot.mouseClick(wizard.button(QtWidgets.QWizard.WizardButton.NextButton), QtCore.Qt.MouseButton.LeftButton)
    settings = wizard.settings
    settings.directory.setText(str(options.directory))
    settings.user_id.setText(str(options.user_id))
    settings.first_name.setText(options.first_name)
    settings.last_name.setText(options.last_name)
    settings.password.setText(options.password)
    settings.confirm_password.setText(options.password)
    settings.port.setValue(options.port)
    for key, value in options.server_properties.items():
        settings.server_property_fields[key].setText(value)
    qtbot.mouseClick(wizard.button(QtWidgets.QWizard.WizardButton.NextButton), QtCore.Qt.MouseButton.LeftButton)
    assert wizard.currentPage() is wizard.review
    qtbot.mouseClick(wizard.button(QtWidgets.QWizard.WizardButton.CommitButton), QtCore.Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not wizard.busy, timeout=60000)
    return wizard


def test_wizard_upgrades_old_database_and_preserves_live_ui_data(request, qtbot, tmp_path, payload, monkeypatch):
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
    original = InstallOptions(tmp_path / "Existing SubSpace", 1000, "Original", "Admin",
                              secrets.token_urlsafe(24), port, {
                                  "email.smtp.host": "smtp.example.invalid",
                                  "email.smtp.port": "587",
                                  "email.smtp.username": "installer-test@example.invalid",
                                  "email.smtp.password": secrets.token_urlsafe(24),
                              })
    from installer import core
    monkeypatch.setattr(core, "validate_java", validate_java)
    install(payload, original, lambda *args: None)
    updated = replace(original, first_name="Updated", password=secrets.token_urlsafe(24))
    database_path = original.directory / "subspace_db.sqlite"
    initial_config = load_config(original.directory / "application.properties")
    initial_server = start_server(original.directory, lambda *args: None)
    initial_client = None
    try:
        initial_client = LiveClient({
            "host": initial_config.host, "port": initial_config.port,
            "use_encryption": initial_config.use_encryption, "user_id": initial_config.user_id,
            "user_name": initial_config.user_name, "password": initial_config.password,
            "system_status_refresh_interval_seconds": 1, "color_scheme": initial_config.color_scheme,
            "plugin_path": initial_config.plugin_path,
        }, tmp_path / "original-client")
        assert initial_client.ready()["connected"] is True
        assert "Preserved topic" in initial_client.command("board_create_topic", name="Preserved topic")
        running_wizard = start_upgrade_wizard(qtbot, payload, updated)
        assert not running_wizard.install_page.complete
        assert "Stop the existing server" in running_wizard.install_page.status.text()
        running_wizard.close()
    finally:
        if initial_client is not None:
            initial_client.close()
        stop_process(initial_server)
    with sqlite3.connect(database_path) as database:
        database.execute("ALTER TABLE Topic DROP COLUMN requiresRoleId")
        database.execute("CREATE TABLE PluginData (id INTEGER PRIMARY KEY, value TEXT)")
        database.execute("INSERT INTO PluginData VALUES (1, 'preserved')")
    (original.directory / "downloads" / "keep.txt").write_text("preserved")
    wizard = start_upgrade_wizard(qtbot, payload, updated)
    assert wizard.install_page.complete, wizard.install_page.status.text()
    assert "existing database was upgraded" in wizard.install_page.status.text()
    backup, = original.directory.parent.glob(original.directory.name + "-backup-*/" + original.directory.name)
    with sqlite3.connect(database_path) as database, sqlite3.connect(backup / "subspace_db.sqlite") as old:
        assert database.execute("SELECT name, requiresRoleId FROM Topic").fetchall() == [
            ("Preserved topic", None)]
        assert old.execute("SELECT name FROM Topic").fetchall() == [("Preserved topic",)]
        assert database.execute("SELECT * FROM PluginData").fetchall() == [(1, "preserved")]
    assert (original.directory / "downloads" / "keep.txt").read_text() == "preserved"

    config = load_config(original.directory / "application.properties")
    server = start_server(original.directory, lambda *args: None)
    client = None
    try:
        client = LiveClient({
            "host": config.host, "port": config.port, "use_encryption": config.use_encryption,
            "user_id": config.user_id, "user_name": config.user_name, "password": config.password,
            "system_status_refresh_interval_seconds": 1, "color_scheme": config.color_scheme,
            "plugin_path": config.plugin_path,
        }, tmp_path / "upgraded-client")
        assert client.ready()["connected"] is True
        topics = client.command("board_create_topic", name="Created after upgrade")
        assert {"Preserved topic", "Created after upgrade"}.issubset(topics)
    finally:
        if client is not None:
            client.close()
        stop_process(server)


def test_installed_database_authenticates_only_chosen_super_admin(request, tmp_path, payload, monkeypatch):
    jar_option = request.config.getoption("--live-server-jar")
    project_option = request.config.getoption("--live-server-project")
    if not jar_option and not project_option:
        raise pytest.UsageError("--live requires --live-server-project or --live-server-jar")
    jar = Path(jar_option) if jar_option else discover_server_jar(Path(project_option))
    with zipfile.ZipFile(jar) as archive:
        application_properties = {
            line.split("=", 1)[0].strip()
            for line in archive.read("BOOT-INF/classes/application.properties").decode("utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#") and "=" in line
        }
    non_database_properties = {
        key for key in application_properties if not key.startswith(("spring.datasource.", "spring.jpa."))
    }
    assert non_database_properties == set(PROPERTY_DEFAULTS)
    shutil.copyfile(jar, payload / "server.jar")
    refresh_manifest(payload)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    options = InstallOptions(tmp_path / "Fresh SubSpace", 1000, "Installer", "Admin",
                             secrets.token_urlsafe(24), port, {
                                 "email.smtp.host": "smtp.example.invalid",
                                 "email.smtp.port": "587",
                                 "email.smtp.username": "installer-test@example.invalid",
                                 "email.smtp.password": secrets.token_urlsafe(24),
                             })
    # Validate real Java here: the ordinary payload fixture stubs only this check.
    from installer import core
    monkeypatch.setattr(core, "validate_java", validate_java)
    directory = install(payload, options, lambda *args: None)
    settings = load_config(directory / "application.properties")
    server_properties = dict(
        line.split("=", 1) for line in (directory / "server.properties").read_text().splitlines())
    assert set(server_properties) == set(PROPERTY_DEFAULTS)
    assert server_properties["logging.level.root"] == "warn"
    assert server_properties["useEncryption"] == str(settings.use_encryption).lower()
    assert server_properties["email.smtp.host"] == "smtp.example.invalid"
    assert server_properties["email.smtp.port"] == "587"
    assert not any(key.startswith(("spring.datasource.", "spring.jpa.")) for key in server_properties)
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
