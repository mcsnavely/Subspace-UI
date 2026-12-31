# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from contextlib import contextmanager
from dataclasses import replace
from functools import partial
from pathlib import Path
import secrets
import shutil
import socket
import sqlite3
import sys
import time
import zipfile

import pytest
from PyQt6 import QtCore, QtWidgets

from config import load_config
from installer.core import InstallOptions, install, validate_java
from installer.server_properties import PROPERTY_DEFAULTS
from installer.server_property_widgets import property_editor_value
from installer.wizard import InstallerWizard
from server_manager.paths import manager_command
from server_manager.registration import register_installation
from server_manager.runtime import INSTALLED, ServerRuntime, ServerTarget
from server_manager.service import LaunchdService, LoginItem, ServerState
from server_manager.settings import ManagerSettings
from tests.installer.conftest import payload, refresh_manifest
from tests.live.harness import LiveClient, discover_server_jar
from utils.theme_files import set_active_theme


pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="Installed servers run under launchd on macOS.")


def installed_service(directory):
    # Run from source: the installed .app in the test payload is only a placeholder.
    return LaunchdService(ServerTarget(INSTALLED, directory), command=manager_command())


def wait_until_running(directory, service, timeout=120):
    runtime = ServerRuntime(ServerTarget(INSTALLED, directory))
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        status = service.status(runtime)
        if status.state == ServerState.RUNNING:
            return status
        if status.state == ServerState.FAILED:
            raise AssertionError(f"The installed server failed: {status.detail}")
        time.sleep(0.5)
    raise AssertionError("The installed server did not start in time.")


@contextmanager
def running_server(directory):
    """Run an installed server in the background through launchd, as the menu-bar app does."""
    service = installed_service(directory)
    service.start()
    try:
        yield wait_until_running(directory, service)
    finally:
        service.forget()


def start_upgrade_wizard(qtbot, payload, options, opened, previous=None):
    """Run the wizard to upgrade options.directory.

    With previous, the wizard must have loaded that installation's settings; only the name and password are typed.
    """
    wizard = InstallerWizard(payload, registration=partial(register_installation, command=manager_command()),
                             opener=opened.append)
    qtbot.addWidget(wizard)
    wizard.show()
    qtbot.mouseClick(wizard.button(QtWidgets.QWizard.WizardButton.NextButton), QtCore.Qt.MouseButton.LeftButton)
    settings = wizard.settings
    settings.directory.setText(str(options.directory))
    if previous is not None:
        assert "loaded from the existing installation" in settings.previous_installation.text()
        assert (settings.user_id.text(), settings.first_name.text(), settings.last_name.text()) == (
            str(previous.user_id), previous.first_name, previous.last_name)
        assert settings.password.text() == settings.confirm_password.text() == previous.password
        assert {key: property_editor_value(key, editor) for key, editor in settings.server_property_fields.items()} \
            == previous.resolved_server_properties()
        settings.first_name.setText(options.first_name)
        settings.password.setText(options.password)
        settings.confirm_password.setText(options.password)
    else:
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
    with running_server(original.directory):
        initial_client = LiveClient({
            "host": initial_config.host, "port": initial_config.port,
            "use_encryption": initial_config.use_encryption, "user_id": initial_config.user_id,
            "user_name": initial_config.user_name, "password": initial_config.password,
            "system_status_refresh_interval_seconds": 1, "color_scheme": initial_config.color_scheme,
            "plugin_path": initial_config.plugin_path,
        }, tmp_path / "original-client")
        try:
            assert initial_client.ready()["connected"] is True
            assert "Preserved topic" in initial_client.command("board_create_topic", name="Preserved topic")
            opened = []
            running_wizard = start_upgrade_wizard(qtbot, payload, updated, opened)
            assert not running_wizard.install_page.complete
            assert "Stop the existing server" in running_wizard.install_page.status.text()
            running_wizard.close()
            assert opened == [], "A blocked upgrade must not open the menu-bar app."
        finally:
            initial_client.close()
    with sqlite3.connect(database_path) as database:
        database.execute("ALTER TABLE Topic DROP COLUMN requiresRoleId")
        database.execute("CREATE TABLE PluginData (id INTEGER PRIMARY KEY, value TEXT)")
        database.execute("INSERT INTO PluginData VALUES (1, 'preserved')")
    (original.directory / "downloads" / "keep.txt").write_text("preserved")
    set_active_theme(original.directory / "application.properties", "cyberpunk")
    opened = []
    wizard = start_upgrade_wizard(qtbot, payload, updated, opened, previous=original)
    service = installed_service(original.directory)
    try:
        assert wizard.install_page.complete, wizard.install_page.status.text()
        assert "existing database was upgraded" in wizard.install_page.status.text()
        # The wizard hands the upgrade to the menu-bar app, which starts the server now and at every login.
        assert wizard.settings.start_at_login.isChecked()
        assert [target.path for target in ManagerSettings().targets] == [original.directory]
        assert LoginItem().enabled and service.starts_at_login
        wait_until_running(original.directory, service)
        qtbot.mouseClick(wizard.button(QtWidgets.QWizard.WizardButton.FinishButton), QtCore.Qt.MouseButton.LeftButton)
        assert opened == [original.directory]
        verify_upgraded_installation(original, tmp_path)
    finally:
        service.forget()


def verify_upgraded_installation(original, tmp_path):
    database_path = original.directory / "subspace_db.sqlite"
    backup, = original.directory.parent.glob(original.directory.name + "-backup-*/" + original.directory.name)
    with sqlite3.connect(database_path) as database, sqlite3.connect(backup / "subspace_db.sqlite") as old:
        assert database.execute("SELECT name, requiresRoleId FROM Topic").fetchall() == [
            ("Preserved topic", None)]
        assert old.execute("SELECT name FROM Topic").fetchall() == [("Preserved topic",)]
        assert database.execute("SELECT * FROM PluginData").fetchall() == [(1, "preserved")]
    assert (original.directory / "downloads" / "keep.txt").read_text() == "preserved"

    config = load_config(original.directory / "application.properties")
    assert config.color_scheme == "cyberpunk"
    client = LiveClient({
        "host": config.host, "port": config.port, "use_encryption": config.use_encryption,
        "user_id": config.user_id, "user_name": config.user_name, "password": config.password,
        "system_status_refresh_interval_seconds": 1, "color_scheme": config.color_scheme,
        "plugin_path": config.plugin_path,
    }, tmp_path / "upgraded-client")
    try:
        assert client.ready()["connected"] is True
        topics = client.command("board_create_topic", name="Created after upgrade")
        assert {"Preserved topic", "Created after upgrade"}.issubset(topics)
    finally:
        client.close()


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
    assert (directory / "SubSpace Server.app").is_dir()
    with running_server(directory):
        client = LiveClient({
            "host": settings.host, "port": settings.port, "use_encryption": settings.use_encryption,
            "user_id": settings.user_id, "user_name": settings.user_name, "password": settings.password,
            "system_status_refresh_interval_seconds": 1, "color_scheme": settings.color_scheme,
            "plugin_path": settings.plugin_path,
        }, tmp_path / "client", False)
        try:
            assert client.ready()["connected"]
            result = client.command("compact_database")
            assert result["success"] is True  # Maintenance is hard-gated to super administrators.
        finally:
            client.close()
    assert not (directory / "server.pid").exists()
