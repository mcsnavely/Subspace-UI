# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

"""Live tests for the SubSpace Server menu-bar app driving real servers through launchd.

Each test isolates the manager's settings and LaunchAgents folder, uses unique launchd labels derived from
temporary paths, and boots every job out afterwards, so the user's own servers and login items are untouched.
"""
from contextlib import closing
import importlib
import json
import logging
import os
from pathlib import Path
import plistlib
import re
import secrets
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
import uuid

import pytest
from PyQt6 import QtCore, QtNetwork, QtWidgets

from installer.server_properties import PROPERTY_DEFAULTS
from installer.server_property_widgets import set_property_editor_value
from server_manager.paths import launch_agents_dir, manager_home
from server_manager.runtime import DEVELOPMENT, INSTALLED, ServerRuntime, ServerTarget
from server_manager.service import MANAGER_LABEL, LaunchdService, LoginItem, ServerState, process_alive
from server_manager.settings import ManagerSettings, discover_default_targets
from server_manager.ui import app as app_module, prompts
from server_manager.ui.app import ServerManagerApplication, instance_name
from server_manager.ui.controller import ServerController
from tests.live.harness import LiveClient, seed_database


pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="The menu-bar app manages servers with launchd.")
START_TIMEOUT = 120000
SMTP = {
    "email.smtp.host": "smtp.example.invalid",
    "email.smtp.port": "587",
    "email.smtp.username": "menu-bar-test@example.invalid",
    "email.smtp.password": "menu-bar-test-password",
}


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def installation(tmp_path, jar, port, smtp_host=SMTP["email.smtp.host"]):
    home = tmp_path / "Live SubSpace"
    home.mkdir()
    shutil.copyfile(jar, home / "server.jar")
    users = seed_database(jar, home / "subspace_db.sqlite", client_count=1)
    (home / "installation.json").write_text(json.dumps({
        "spring": {"server.port": port, "spring.datasource.url": f"jdbc:sqlite:{home / 'subspace_db.sqlite'}",
                   **SMTP, "email.smtp.host": smtp_host},
    }))
    return home, users


def client_config(user, port, directory):
    return {**user, "host": "127.0.0.1", "port": port, "use_encryption": True,
            "system_status_refresh_interval_seconds": 1, "color_scheme": "light",
            "message_poll_interval_seconds": 300, "plugin_path": str(directory / "plugin-modules")}


def caffeinate_watches(pid):
    processes = subprocess.run(["ps", "-axo", "command"], capture_output=True, text=True, check=True).stdout
    return f"caffeinate -i -w {pid}" in processes


def menu_action(menu, text):
    return next(action for action in menu.actions() if action.text() == text)


def click(qtbot, widget):
    assert widget.isEnabled(), widget.text()
    # A check box only toggles when its indicator or label is clicked, not its stretched center.
    position = (QtCore.QPoint(8, widget.height() // 2) if isinstance(widget, QtWidgets.QCheckBox)
                else widget.rect().center())
    qtbot.mouseClick(widget, QtCore.Qt.MouseButton.LeftButton, pos=position)


@pytest.fixture
def answers(monkeypatch):
    """Answer the app's sheets and dialogs the way a user would, without blocking on modal UI."""
    state = {"directory": "", "editor": None, "errors": []}
    monkeypatch.setattr(prompts, "confirm", lambda *args, **kwargs: True)
    monkeypatch.setattr(prompts, "choose_directory", lambda *args, **kwargs: state["directory"])
    monkeypatch.setattr(prompts, "show_error", lambda parent, title, text: state["errors"].append((title, text)))

    def edit(dialog):
        state["editor"](dialog)
        dialog.accept()
        return dialog.result() == QtWidgets.QDialog.DialogCode.Accepted

    monkeypatch.setattr(prompts, "edit", edit)
    return state


@pytest.fixture
def menu_bar_app(qtbot, tmp_path, monkeypatch):
    """Start menu-bar app instances like a login would, and boot out every launchd job they created."""
    applications = []
    # Keep a developer's real ~/SubSpace installation out of the test (and out of teardown's forget()).
    empty_home = tmp_path / "empty-home"
    monkeypatch.setattr(app_module, "discover_default_targets",
                        lambda settings: discover_default_targets(settings, home=empty_home))

    def open_app():
        settings = ManagerSettings()
        controller = ServerController(settings, poll_milliseconds=300)
        application = ServerManagerApplication(QtWidgets.QApplication.instance(), settings, controller,
                                               f"subspace-live-{uuid.uuid4().hex}")
        qtbot.addWidget(application.window)
        application.start()
        applications.append(application)
        return application

    yield open_app
    for application in applications:
        application.controller.shutdown()
        application.menu_bar.hide()
        application.server.close()
    for target in ManagerSettings().targets:
        LaunchdService(target).forget()
    for path in launch_agents_dir().glob("*.plist") if launch_agents_dir().exists() else ():
        path.unlink()


def wait_for(qtbot, controller, state, timeout=START_TIMEOUT, condition=lambda status: True):
    qtbot.waitUntil(lambda: controller.status is not None and controller.status.state == state
                    and condition(controller.status), timeout=timeout)
    return controller.status


def test_terminal_property_specs_match_the_menu_bar_settings(request, monkeypatch):
    project = request.config.getoption("--live-server-project")
    if not project:
        pytest.skip("Requires --live-server-project for the server's property definitions.")
    monkeypatch.syspath_prepend(str(Path(project).expanduser().resolve() / "tools"))
    server_properties = importlib.import_module("server_properties")
    assert {spec.key: spec.default for spec in server_properties.PROPERTY_SPECS} == PROPERTY_DEFAULTS


def test_menu_bar_app_runs_an_installed_server_in_the_background(qtbot, tmp_path, live_server_jar,
                                                                 menu_bar_app, answers, caplog):
    caplog.set_level(logging.INFO)
    port = free_port()
    home, users = installation(tmp_path, live_server_jar, port)
    target = ServerTarget(INSTALLED, home)
    service = LaunchdService(target)
    app = menu_bar_app()
    menu = app.menu_bar
    window = app.window

    answers["directory"] = str(home)
    menu_action(menu.servers_menu, "Add Installed Server…").trigger()
    assert app.controller.target == target
    assert window.general.target_combo.currentText() == target.name

    menu.pane_actions["settings"].trigger()
    assert window.isVisible() and window.windowTitle() == "Settings"
    secret = secrets.token_urlsafe(18)
    window.settings_pane.editors["subspace.system.name"].setText("Menu Bar Live Test")
    password_editor = window.settings_pane.editors["email.smtp.password"]
    assert password_editor.echoMode() == QtWidgets.QLineEdit.EchoMode.Password
    password_editor.setText(secret)
    click(qtbot, window.settings_pane.save_button)
    saved = (home / "server.properties").read_text()
    assert "subspace.system.name=Menu Bar Live Test" in saved
    assert f"email.smtp.password={secret}" in saved
    assert (home / "server.properties").stat().st_mode & 0o777 == 0o600
    assert "Saved server settings" in caplog.text
    assert secret not in caplog.text

    menu.start_action.trigger()
    running = wait_for(qtbot, app.controller, ServerState.RUNNING)
    java_pid = running.pid
    assert service.service_pid()
    assert menu.stop_action.isEnabled() and not menu.start_action.isEnabled()
    assert f"{target.name}: Running" == menu.status_action.text()
    client = LiveClient(client_config(users[0], port, tmp_path / "client"), tmp_path / "client")
    try:
        assert client.ready()["connected"] is True
        (home / "server.jar").write_bytes(b"rebuilding jar")
        assert int(client.command("create_room", name="Room after rebuild")) > 0
        assert "Topic after rebuild" in client.command("board_create_topic", name="Topic after rebuild")
    finally:
        client.close()
    shutil.copyfile(live_server_jar, home / "server.jar")

    assert menu.keep_awake_action.isChecked()
    qtbot.waitUntil(lambda: caffeinate_watches(java_pid), timeout=15000)
    assert "caffeinate" in subprocess.run(["pmset", "-g", "assertions"], capture_output=True, text=True).stdout
    menu.keep_awake_action.trigger()
    qtbot.waitUntil(lambda: not caffeinate_watches(java_pid), timeout=15000)
    window.present("general")
    click(qtbot, window.general.keep_awake)
    qtbot.waitUntil(lambda: caffeinate_watches(java_pid), timeout=15000)

    click(qtbot, window.general.restart_button)
    restarted = wait_for(qtbot, app.controller, ServerState.RUNNING,
                         condition=lambda status: status.pid and status.pid != java_pid and not app.controller.busy)
    assert not process_alive(java_pid)
    java_pid = restarted.pid

    click(qtbot, window.general.start_at_login)
    with service.login_plist.open("rb") as source:
        login_job = plistlib.load(source)
    assert login_job["RunAtLoad"] is True and "KeepAlive" not in login_job
    assert login_job["ProgramArguments"][-2:] == [INSTALLED, str(home)]
    menu.open_at_login_action.trigger()
    assert LoginItem().enabled

    # Logging out boots the user's launchd jobs out; logging in bootstraps the LaunchAgents again.
    subprocess.run(["launchctl", "bootout", f"{service.domain}/{service.label}"], check=True, timeout=30)
    wait_for(qtbot, app.controller, ServerState.STOPPED)
    assert not process_alive(java_pid)
    assert "Server stopped." in (home / "server.log").read_text(errors="replace")
    subprocess.run(["launchctl", "bootstrap", service.domain, str(service.login_plist)], check=True, timeout=30)
    java_pid = wait_for(qtbot, app.controller, ServerState.RUNNING).pid

    app.quit()
    assert process_alive(java_pid), "Quitting the menu-bar app must leave the server running."
    app = menu_bar_app()
    window = app.window
    assert wait_for(qtbot, app.controller, ServerState.RUNNING).pid == java_pid
    app.menu_bar.pane_actions["logs"].trigger()
    assert window.windowTitle() == "Logs"
    assert "[SubSpace Server]" in window.logs.text.toPlainText()
    window.logs.mode.setCurrentIndex(1)
    assert "Keeping the Mac awake" in window.logs.text.toPlainText()

    window.present("general")
    click(qtbot, window.general.stop_button)
    wait_for(qtbot, app.controller, ServerState.STOPPED, condition=lambda status: not app.controller.busy)
    assert not process_alive(java_pid)
    assert service.service_pid() is None

    def new_role(dialog):
        dialog.name.setText("Live Moderators")

    answers["editor"] = new_role
    app.menu_bar.pane_actions["roles"].trigger()
    click(qtbot, window.roles.add_button)
    assert "Live Moderators" in [window.roles.display_name(record) for record in window.roles.records]

    def rename_role(dialog):
        dialog.name.setText("Live Hosts")

    answers["editor"] = rename_role
    window.roles.table.selectRow(next(row for row in range(window.roles.table.rowCount())
                                      if window.roles.table.item(row, 0).text() == "Live Moderators"))
    click(qtbot, window.roles.edit_button)
    role_names = [window.roles.display_name(record) for record in window.roles.records]
    assert "Live Hosts" in role_names and "Live Moderators" not in role_names

    def new_user(dialog):
        dialog.first_name.setText("Menu")
        dialog.last_name.setText("Bar")
        dialog.password.setText("menu-bar-password")
        next(check for check in dialog.role_checks if check.text() == "Live Hosts").setChecked(True)

    answers["editor"] = new_user
    app.menu_bar.pane_actions["users"].trigger()
    click(qtbot, window.users.add_button)
    created = next(row for row in range(window.users.table.rowCount())
                   if window.users.table.item(row, 0).text() == "Menu Bar")
    assert window.users.table.item(created, 1).text() == "Live Hosts"

    def rename_user(dialog):
        dialog.last_name.setText("App")

    answers["editor"] = rename_user
    window.users.table.selectRow(created)
    click(qtbot, window.users.edit_button)
    created = next(row for row in range(window.users.table.rowCount())
                   if window.users.table.item(row, 0).text() == "Menu App")
    window.users.table.selectRow(created)
    click(qtbot, window.users.remove_button)
    assert "Menu App" not in [window.users.display_name(record) for record in window.users.records]
    assert answers["errors"] == []

    window.present("general")
    menu_action(app.menu_bar.servers_menu, "Remove from List…").trigger()
    qtbot.waitUntil(lambda: app.controller.target is None and not app.controller.busy, timeout=30000)
    assert not service.login_plist.exists()
    assert not service.session_plist.exists()
    assert (home / "subspace_db.sqlite").is_file(), "Removing a server from the list must not delete its files."


def job_pid(label):
    result = subprocess.run(["launchctl", "print", f"gui/{os.getuid()}/{label}"],
                            capture_output=True, text=True, timeout=15)
    match = re.search(r"^\tpid = (\d+)", result.stdout, re.MULTILINE) if result.returncode == 0 else None
    return int(match.group(1)) if match else None


def real_manager_running():
    if job_pid(MANAGER_LABEL) is not None:
        return True
    probe = QtNetwork.QLocalSocket()
    probe.connectToServer(instance_name())
    connected = probe.waitForConnected(500)
    probe.abort()
    return connected


def test_login_starts_the_app_and_server_and_logout_stops_them(qtbot, tmp_path, live_server_jar):
    """Replay what launchd does at login (bootstrap each LaunchAgent) and logout (SIGTERM, then SIGKILL)."""
    if real_manager_running():
        pytest.skip("Quit your own SubSpace Server menu-bar app first; its login item uses the same label.")
    port = free_port()
    home, _users = installation(tmp_path, live_server_jar, port)
    target = ServerTarget(INSTALLED, home)
    ManagerSettings().add(target)
    service = LaunchdService(target)
    login_item = LoginItem()
    login_item.set_enabled(True)
    service.set_start_at_login(True)
    manager_log = manager_home() / "manager.log"
    try:
        for plist in (service.login_plist, login_item.path):
            subprocess.run(["launchctl", "bootstrap", service.domain, str(plist)], check=True, timeout=30)
        qtbot.waitUntil(lambda: service.status(ServerRuntime(target)).state == ServerState.RUNNING,
                        timeout=START_TIMEOUT)
        qtbot.waitUntil(lambda: manager_log.is_file() and
                        "SubSpace Server menu-bar app started." in manager_log.read_text(), timeout=30000)
        java_pid = service.status(ServerRuntime(target)).pid
        supervisor_pid = service.service_pid()
        assert supervisor_pid
        app_pid = job_pid(MANAGER_LABEL)
        assert app_pid and process_alive(app_pid)
        qtbot.waitUntil(lambda: caffeinate_watches(java_pid), timeout=15000)

        with service.login_plist.open("rb") as source:
            exit_timeout = plistlib.load(source)["ExitTimeOut"]
        started = time.monotonic()
        for label in (MANAGER_LABEL, service.label):
            subprocess.run(["launchctl", "bootout", f"{service.domain}/{label}"], check=True, timeout=30)
        qtbot.waitUntil(lambda: not any(map(process_alive, (java_pid, supervisor_pid, app_pid))),
                        timeout=exit_timeout * 1000)
        assert time.monotonic() - started < exit_timeout, "The server must stop before launchd kills it."
        server_log = (home / "server.log").read_text(errors="replace")
        assert "Stopping the server (SIGTERM)." in server_log and "Server stopped." in server_log
        assert not caffeinate_watches(java_pid), "Logging out must release the idle-sleep assertion."
        assert service.login_plist.is_file() and login_item.enabled, "Login items must survive logout."
    finally:
        subprocess.run(["launchctl", "bootout", f"{service.domain}/{MANAGER_LABEL}"],
                       capture_output=True, timeout=30)
        service.forget()
        login_item.set_enabled(False)


@pytest.mark.parametrize("problem", ["port in use", "missing email host"])
def test_menu_bar_app_reports_servers_that_cannot_run(qtbot, tmp_path, live_server_jar, menu_bar_app, answers,
                                                      problem):
    occupied = socket.socket()
    occupied.bind(("127.0.0.1", 0))
    port = occupied.getsockname()[1]
    home, _users = installation(tmp_path, live_server_jar, port,
                                smtp_host="" if problem == "missing email host" else SMTP["email.smtp.host"])
    app = menu_bar_app()
    try:
        answers["directory"] = str(home)
        menu_action(app.menu_bar.servers_menu, "Add Installed Server…").trigger()
        if problem == "port in use":
            occupied.listen()
            status = wait_for(qtbot, app.controller, ServerState.EXTERNAL, timeout=15000)
            assert str(os.getpid()) in status.detail
            assert not app.menu_bar.start_action.isEnabled()
            assert not app.window.general.start_button.isEnabled()
            return
        occupied.close()
        notes = []
        app.controller.notification.connect(lambda *note: notes.append(note))
        app.menu_bar.start_action.trigger()
        status = wait_for(qtbot, app.controller, ServerState.FAILED)
        assert "See the server log" in status.detail
        assert ("SubSpace server could not start", status.detail, True) in notes
        assert app.menu_bar.start_action.isEnabled()
        log = (home / "server.log").read_text(errors="replace")
        assert "Property 'email.smtp.host' is required" in log
        assert "Server stopped after a failed start." in log
    finally:
        occupied.close()


def test_menu_bar_app_prepares_and_runs_a_development_build(qtbot, tmp_path, live_server_jar, menu_bar_app,
                                                           answers):
    project = tmp_path / "SubSpace-Server"
    (project / "build" / "libs").mkdir(parents=True)
    shutil.copyfile(live_server_jar, project / "build" / "libs" / "subspace-live.jar")
    port = free_port()
    app = menu_bar_app()
    window = app.window
    answers["directory"] = str(project)
    menu_action(app.menu_bar.servers_menu, "Add Development Build…").trigger()
    assert app.controller.target == ServerTarget(DEVELOPMENT, project)
    assert window.general.info["kind"].text() == "Development build"

    app.menu_bar.pane_actions["settings"].trigger()
    for key, value in {**SMTP, "server.port": str(port)}.items():
        set_property_editor_value(key, window.settings_pane.editors[key], value)
    click(qtbot, window.settings_pane.save_button)
    assert f"server.port={port}" in (project / "build" / "libs" / "application.properties").read_text()

    app.menu_bar.create_database_action.trigger()
    qtbot.waitUntil(lambda: not app.controller.busy, timeout=START_TIMEOUT)
    click(qtbot, window.general.load_database_button)
    qtbot.waitUntil(lambda: not app.controller.busy, timeout=START_TIMEOUT)
    with closing(sqlite3.connect(project / "build" / "libs" / "subspace_db.sqlite")) as connection:
        assert connection.execute("SELECT COUNT(*) FROM PropertyGroup").fetchone()[0] > 0
    assert answers["errors"] == []

    password = secrets.token_urlsafe(18)

    def administrator(dialog):
        dialog.first_name.setText("Development")
        dialog.last_name.setText("Admin")
        dialog.password.setText(password)
        for check in dialog.role_checks:
            role = next(record for record in window.users.roles if str(record["id"]) == check.property("roleId"))
            check.setChecked(bool(role["role"].get("superAdmin")))

    answers["editor"] = administrator
    app.menu_bar.pane_actions["users"].trigger()
    click(qtbot, window.users.add_button)
    user = next(record for record in window.users.records if window.users.display_name(record) == "Development Admin")

    window.present("general")
    click(qtbot, window.general.start_button)
    wait_for(qtbot, app.controller, ServerState.RUNNING)
    assert not window.general.client_button.isVisible()
    client = LiveClient(client_config({"user_id": str(user["id"]), "user_name": "Development Admin",
                                       "password": password}, port, tmp_path / "client"), tmp_path / "client")
    try:
        assert client.ready()["connected"] is True
        assert "Development topic" in client.command("board_create_topic", name="Development topic")
    finally:
        client.close()
    app.menu_bar.stop_action.trigger()
    wait_for(qtbot, app.controller, ServerState.STOPPED, condition=lambda status: not app.controller.busy)
