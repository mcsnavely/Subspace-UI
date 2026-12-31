# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from concurrent.futures import Future
import sys
from unittest.mock import Mock

import pytest
from PyQt6 import QtCore, QtWidgets

from installer.server_properties import PROPERTY_DEFAULTS
from server_manager import __version__
from server_manager.runtime import DEVELOPMENT, INSTALLED, ServerRuntime, ServerTarget, hash_password
from server_manager.service import ServerState, ServerStatus
from server_manager.settings import ManagerSettings
from server_manager.ui import prompts
from server_manager.ui.controller import ServerController
from server_manager.ui.icons import status_dot, status_icon
from server_manager.ui.menu_bar import MenuBarItem
from server_manager.ui import window as window_module
from server_manager.ui.window import ManagerWindow


class InlineExecutor:
    def submit(self, work):
        future = Future()
        try:
            future.set_result(work())
        except Exception as error:
            future.set_exception(error)
        return future

    def shutdown(self, wait=True, cancel_futures=False):
        self.shut_down = True


class FakeService:
    def __init__(self):
        self.status_value = ServerStatus(ServerState.STOPPED, 1776)
        self.calls = []
        self.starts_at_login = False
        self.pid = None
        self.error = None

    def __call__(self, target):
        self.target = target
        return self

    def status(self, runtime):
        if self.error:
            raise self.error
        return self.status_value

    def service_pid(self):
        return self.pid

    def _record(self, name):
        self.calls.append(name)
        if self.error:
            raise self.error

    def start(self):
        self._record("start")
        self.status_value = ServerStatus(ServerState.RUNNING, 1776, 4321, "Listening on port 1776")

    def stop(self):
        self._record("stop")
        self.status_value = ServerStatus(ServerState.STOPPED, 1776)

    def restart(self):
        self._record("restart")

    def forget(self):
        self._record("forget")

    def set_start_at_login(self, enabled):
        if self.error:
            raise self.error
        self.starts_at_login = enabled


class FakeLoginItem:
    enabled = False

    def set_enabled(self, enabled):
        if isinstance(enabled, Exception):
            raise enabled
        self.enabled = enabled


def flush():
    for _ in range(3):
        QtCore.QCoreApplication.processEvents()


@pytest.fixture
def prompts_log(monkeypatch):
    """Answer every prompt without showing modal UI and record what was asked."""
    log = Mock(confirm=Mock(return_value=True), choose_directory=Mock(return_value=""), edit=Mock(return_value=True))
    monkeypatch.setattr(prompts, "confirm", log.confirm)
    monkeypatch.setattr(prompts, "show_error", log.show_error)
    monkeypatch.setattr(prompts, "choose_directory", log.choose_directory)
    monkeypatch.setattr(prompts, "edit", log.edit)
    return log


@pytest.fixture
def fake_service():
    return FakeService()


@pytest.fixture
def controller(qtbot, target, fake_service):
    settings = ManagerSettings()
    settings.add(target)
    controller = ServerController(settings, fake_service, ServerRuntime, FakeLoginItem(), InlineExecutor(),
                                  platform="darwin")
    yield controller
    controller.shutdown()


@pytest.fixture
def window(qtbot, controller, prompts_log):
    window = ManagerWindow(controller)
    qtbot.addWidget(window)
    controller.refresh()
    flush()
    return window


@pytest.fixture
def menu(qtbot, controller, window):
    quit_application = Mock()
    item = MenuBarItem(controller, window, quit_application)
    item.quit_application_mock = quit_application
    yield item
    item.hide()


def test_controller_serializes_operations_and_reports_results(controller, fake_service):
    busy, notes = [], []
    controller.busy_changed.connect(busy.append)
    controller.notification.connect(lambda *args: notes.append(args))
    assert controller.start()
    assert controller.busy
    assert not controller.stop()
    assert notes[-1][0] == "SubSpace Server is busy"
    flush()
    assert busy == [True, False] and fake_service.calls == ["start"]
    flush()
    assert controller.status.state == ServerState.RUNNING and controller.server_running
    controller.stop()
    flush()
    assert controller.status.state == ServerState.STOPPED
    controller.restart()
    flush()
    assert fake_service.calls == ["start", "stop", "restart"]


def test_controller_reports_failures_and_unexpected_stops(controller, fake_service):
    notes = []
    controller.notification.connect(lambda *args: notes.append(args))
    fake_service.error = RuntimeError("launchd refused")
    controller.start()
    flush()
    assert notes[-1] == ("Unable to start the server", "launchd refused", True)
    assert controller.status.state == ServerState.FAILED
    fake_service.error = None
    fake_service.status_value = ServerStatus(ServerState.RUNNING, 1776, 1)
    controller.refresh()
    flush()
    fake_service.status_value = ServerStatus(ServerState.FAILED, 1776, None, "Exited with code 1.")
    controller.refresh()
    flush()
    assert notes[-1] == ("SubSpace server stopped unexpectedly", "Exited with code 1.", True)
    fake_service.status_value = ServerStatus(ServerState.STARTING, 1776, 2)
    controller.refresh()
    flush()
    fake_service.status_value = ServerStatus(ServerState.FAILED, 1776, None, "See the server log.")
    controller.refresh()
    flush()
    assert notes[-1] == ("SubSpace server could not start", "See the server log.", True)


def test_controller_marks_a_stopping_server_and_skips_overlapping_refreshes(controller, fake_service):
    fake_service.status_value = ServerStatus(ServerState.RUNNING, 1776, 1)
    controller.refresh()
    flush()
    states = []
    controller.status_changed.connect(lambda status: states.append(status.state if status else None))
    controller._operation = "stop"
    controller._apply_status(controller.status)
    assert states[-1] == ServerState.STOPPING
    controller._operation = None
    controller._refreshing = True
    controller.refresh()
    assert len(states) == 1


def test_database_commands_pause_and_resume_a_running_server(controller, fake_service, runtime):
    finished = []
    fake_service.pid = 99
    assert controller.database_command("--create-db", on_success=finished.append)
    flush()
    assert fake_service.calls == ["stop", "start"]
    assert finished == ["database --create-db"]
    fake_service.pid = None
    fake_service.calls.clear()
    controller.database_command("--load-db")
    flush()
    assert fake_service.calls == []


def test_toggles_targets_and_client_errors(controller, fake_service, tmp_path, installed_home):
    notes = []
    controller.notification.connect(lambda *args: notes.append(args))
    controller.set_keep_awake(False)
    assert not controller.keep_awake
    controller.set_server_starts_at_login(True)
    assert controller.server_starts_at_login
    fake_service.error = RuntimeError("denied")
    controller.set_server_starts_at_login(False)
    assert notes[-1][0] == "Unable to change Start at Login"
    fake_service.error = None
    controller.set_opens_at_login(True)
    assert controller.opens_at_login
    controller.set_opens_at_login(OSError("read-only"))
    assert notes[-1][0] == "Unable to change Open at Login"
    controller.open_client()
    assert notes[-1][0] == "Unable to open the SubSpace client"
    with pytest.raises(ValueError):
        controller.add_target(INSTALLED, tmp_path / "missing")
    project = tmp_path / "Server"
    (project / "build" / "libs").mkdir(parents=True)
    added = controller.add_target(DEVELOPMENT, project)
    assert controller.target == added
    controller.select_target(ServerTarget(INSTALLED, installed_home))
    assert controller.remove_target(added)
    flush()
    assert fake_service.calls[-1] == "forget" and added not in controller.settings.targets


def test_controller_without_a_target_explains_what_to_do(qtbot, fake_service):
    controller = ServerController(ManagerSettings(), fake_service, ServerRuntime, FakeLoginItem(), InlineExecutor())
    notes = []
    controller.notification.connect(lambda *args: notes.append(args))
    controller.refresh()
    assert controller.status is None
    assert not controller.start()
    assert notes[-1][0] == "No server selected"
    with pytest.raises(RuntimeError, match="Add a SubSpace server"):
        controller.runtime()
    assert not controller.keep_awake and not controller.server_starts_at_login
    controller.set_keep_awake(True)
    controller.timer.setInterval(10_000)
    controller.start_polling()
    assert controller.timer.isActive()
    controller.shutdown()


def test_status_refresh_errors_and_target_switches_are_handled(controller, fake_service, caplog):
    fake_service.error = OSError("lsof crashed")
    controller.refresh()
    flush()
    assert controller.status.state == ServerState.FAILED and "lsof crashed" in caplog.text
    fake_service.error = None
    stale = Future()
    controller.executor.submit = lambda work: stale
    controller.refresh()
    controller.settings.remove(controller.target)
    stale.set_result(ServerStatus(ServerState.RUNNING))
    flush()
    assert controller.status.state == ServerState.FAILED


def test_real_executor_delivers_results_on_the_ui_thread(qtbot, target, fake_service):
    settings = ManagerSettings()
    settings.add(target)
    controller = ServerController(settings, fake_service, ServerRuntime, FakeLoginItem())
    with qtbot.waitSignal(controller.status_changed, timeout=5000):
        controller.refresh()
    assert controller.status.state == ServerState.STOPPED
    controller.shutdown()


def test_window_uses_a_settings_style_toolbar_of_panes(window, controller):
    # Qt only honours the unified title/toolbar flag on macOS.
    assert window.unifiedTitleAndToolBarOnMac() == (sys.platform == "darwin")
    assert [action.text() for action in window.toolbar.actions()] == ["General", "Settings", "Users", "Roles", "Logs"]
    for key, title in (("settings", "Settings"), ("users", "Users"), ("roles", "Roles"), ("logs", "Logs")):
        window.pane_actions[key].trigger()
        assert window.windowTitle() == title and window.current_pane() == key
    window.present("general")
    assert window.isVisible() and window.windowTitle() == "General"


def test_general_pane_reflects_status_and_runs_actions(window, controller, fake_service):
    general = window.general
    assert general.state_label.text() == "Stopped"
    assert general.start_button.isEnabled() and not general.stop_button.isEnabled()
    assert general.info["kind"].text() == "Installed server"
    assert general.info["port"].text() == "1776"
    general.start_button.click()
    flush()
    assert general.state_label.text() == "Running" and general.info["pid"].text() == "4321"
    assert general.stop_button.isEnabled() and general.client_button.isEnabled()
    general.keep_awake.setChecked(False)
    general.start_at_login.setChecked(True)
    general.open_at_login.setChecked(True)
    assert not controller.keep_awake and fake_service.starts_at_login and controller.opens_at_login
    fake_service.status_value = ServerStatus(ServerState.EXTERNAL, 1776, None, "Port 1776 is used by another program")
    controller.refresh()
    flush()
    assert not general.start_button.isEnabled() and "another program" in general.detail_label.text()


def test_general_pane_reports_unreadable_server_files(window, controller):
    (controller.target.path / "server.jar").unlink()
    window.general.reload_info()
    assert "No installed server jar" in window.general.info["jar"].text()


def test_adding_switching_and_removing_servers(window, controller, prompts_log, tmp_path, fake_service):
    window.add_installed_server()
    assert len(controller.settings.targets) == 1
    prompts_log.choose_directory.return_value = str(tmp_path / "not-a-server")
    window.add_installed_server()
    assert prompts_log.show_error.call_args.args[1] == "This Folder Can’t Be Added"
    project = tmp_path / "Server"
    (project / "build" / "libs").mkdir(parents=True)
    prompts_log.choose_directory.return_value = str(project)
    window.add_development_build()
    combo = window.general.target_combo
    assert combo.count() == 2 and combo.currentText() == "Server (development build)"
    assert window.general.info["kind"].text() == "Development build"
    assert not window.general.client_button.isVisible()
    combo.activated.emit(0)
    assert controller.target.kind == INSTALLED
    window.show_pane("logs")
    window.remove_server()
    flush()
    assert fake_service.calls == ["forget"] and controller.target.kind == DEVELOPMENT
    window.remove_server()
    flush()
    assert controller.target is None
    assert window.general.state_label.text() == "No server"
    assert not window.pane_actions["users"].isEnabled() and window.current_pane() == "general"
    window.remove_server()
    window.database_command("--create-db")
    assert prompts_log.show_error.call_args.args[1] == "Unable to Update the Database"


def test_database_buttons_confirm_before_running(window, controller, prompts_log, fake_service):
    prompts_log.confirm.return_value = False
    window.general.create_database_button.click()
    assert fake_service.calls == []
    prompts_log.confirm.return_value = True
    window.general.load_database_button.click()
    flush()
    assert prompts_log.confirm.call_args.args[1] == "Load Seed Data?"


def test_settings_pane_edits_every_server_property(window, controller, runtime, prompts_log, fake_service):
    window.show_pane("settings")
    pane = window.settings_pane
    assert set(pane.editors) == set(PROPERTY_DEFAULTS)
    assert pane.editors["email.smtp.password"].echoMode() == QtWidgets.QLineEdit.EchoMode.Password
    assert not pane.editors["spring.main.allow-bean-definition-overriding"].isEnabled()
    pane.editors["subspace.system.name"].setText("Test System")
    pane.save()
    assert runtime.read_properties()["subspace.system.name"] == "Test System"
    assert pane.message.text() == "Settings saved."
    controller.start()
    flush()
    pane.save()
    flush()
    assert fake_service.calls[-1] == "restart"
    pane.editors["email.smtp.host"].setText("")
    pane.save()
    assert prompts_log.show_error.call_args.args[1] == "Unable to Save Settings"
    runtime.properties_path.write_text("server.port=web\n")
    pane.reload()
    assert "Unable to load server settings" in pane.message.text() and not pane.save_button.isEnabled()


def test_users_and_roles_panes_manage_records(window, controller, runtime, prompts_log, monkeypatch):
    window.show_pane("roles")
    assert window.roles.message.text() == "No roles yet. Click + to add one."

    def save_role(dialog):
        dialog.name.setText("Member")
        dialog.accept()
        return True

    prompts_log.edit.side_effect = save_role
    window.roles.add_button.click()
    assert window.roles.table.item(0, 0).text() == "Member"
    window.roles.table.selectRow(0)
    assert window.roles.edit_button.isEnabled()
    window.roles.edit_button.click()
    role_id = runtime.roles()[0]["id"]

    def save_user(dialog):
        dialog.first_name.setText("Ada")
        dialog.last_name.setText("Lovelace")
        dialog.password.setText("secret")
        dialog.role_checks[0].setChecked(True)
        dialog.accept()
        return True

    window.show_pane("users")
    prompts_log.edit.side_effect = save_user
    window.users.add_button.click()
    assert [window.users.table.item(0, column).text() for column in range(3)] == ["Ada Lovelace", "Member", "Active"]
    assert runtime.users()[0]["user"]["passwordHash"] == hash_password("secret")
    assert runtime.users()[0]["user"]["assignedRoleIds"] == [str(role_id)]
    window.users.add_button.click()
    assert "already exists" in prompts_log.show_error.call_args.args[2]
    window.users.table.selectRow(0)
    prompts_log.edit.side_effect = lambda dialog: False
    window.users.edit_selected()
    prompts_log.confirm.return_value = False
    window.users.delete_selected()
    assert len(runtime.users()) == 1
    prompts_log.confirm.return_value = True
    window.users.remove_button.click()
    assert runtime.users() == []
    window.show_pane("roles")
    window.roles.table.selectRow(0)
    window.roles.delete_selected()
    assert runtime.roles() == []
    window.roles.delete_selected()
    window.roles.edit_selected()
    window.users.edit_selected()
    runtime.database_path.unlink()
    window.users.reload()
    assert "does not exist yet" in window.users.message.text()


def test_user_status_column_shows_bans(window, runtime):
    runtime.save_user(None, {"firstName": "A", "lastName": "B", "passwordHash": "h", "banned": True})
    runtime.save_user(None, {"firstName": "C", "lastName": "D", "passwordHash": "h", "blackListed": True})
    window.show_pane("users")
    assert [window.users.table.item(row, 2).text() for row in range(2)] == ["Banned", "Blacklisted"]


def test_logs_pane_switches_views_and_reveals_the_file(window, runtime, monkeypatch, prompts_log):
    runtime.log_path.write_text("\n".join(f"line {number}" for number in range(600)))
    window.show_pane("logs")
    assert window.logs.text.toPlainText().splitlines()[0] == "line 100"
    window.logs.mode.setCurrentIndex(1)
    assert window.logs.text.toPlainText().splitlines()[0] == "line 0"
    popen = Mock()
    monkeypatch.setattr("server_manager.ui.window.subprocess.Popen", popen)
    window.logs.reveal_button.click()
    expected = ["open", "-R", str(runtime.log_path)] if sys.platform == "darwin" else None
    if expected:
        assert popen.call_args.args[0] == expected
    popen.side_effect = OSError("no finder")
    window.logs.reveal()
    assert prompts_log.show_error.call_args.args[2] == "no finder"
    window.controller.settings.remove(window.controller.target)
    window.logs.reload()
    assert "Add a SubSpace server" in window.logs.text.toPlainText()
    window.logs.reveal()
    assert "Add a SubSpace server" in prompts_log.show_error.call_args.args[2]


def test_menu_bar_mirrors_status_and_actions(menu, controller, window, fake_service):
    texts = [action.text() for action in menu.menu.actions() if action.text()]
    for expected in ("Start Server", "Stop Server", "Restart Server", "Open SubSpace Client", "Server", "Database",
                     "Server Settings…", "Users…", "Roles…", "View Logs…", "Keep Mac Awake While Running",
                     "Start Server at Login", "Open at Login", "About SubSpace Server", "Quit SubSpace Server"):
        assert expected in texts
    assert menu.status_action.text() == f"{controller.target.name}: Stopped"
    assert menu.start_action.isEnabled() and not menu.stop_action.isEnabled()
    assert menu.icon().isMask()
    menu.start_action.trigger()
    flush()
    menu.menu.aboutToShow.emit()
    assert not menu.start_action.isEnabled() and menu.stop_action.isEnabled()
    assert menu.detail_action.text() == "Listening on port 1776 · PID 4321" and menu.client_action.isEnabled()
    assert menu.toolTip() == "SubSpace Server — Running"
    menu.keep_awake_action.trigger()
    menu.start_at_login_action.trigger()
    menu.open_at_login_action.trigger()
    assert not controller.keep_awake and fake_service.starts_at_login and controller.opens_at_login
    menu.pane_actions["users"].trigger()
    assert window.current_pane() == "users"
    menu.create_database_action.trigger()
    assert window.current_pane() == "general"
    menu.load_database_action.trigger()
    menu._activated(QtWidgets.QSystemTrayIcon.ActivationReason.DoubleClick)
    menu.quit_action.trigger()
    menu.quit_application_mock.assert_called_once()


def test_menu_bar_server_submenu_switches_and_adds_servers(menu, controller, window, prompts_log, tmp_path):
    project = tmp_path / "Server"
    (project / "build" / "libs").mkdir(parents=True)
    prompts_log.choose_directory.return_value = str(project)
    [action for action in menu.servers_menu.actions() if action.text() == "Add Development Build…"][0].trigger()
    menu.update_menu()
    names = [action.text() for action in menu.servers_menu.actions() if action.isCheckable()]
    assert names == [controller.settings.targets[0].name, "Server (development build)"]
    assert [action.isChecked() for action in menu.servers_menu.actions() if action.isCheckable()] == [False, True]
    assert not menu.client_action.isVisible()
    menu.servers_menu.actions()[0].trigger()
    assert controller.target.kind == INSTALLED
    menu.update_menu()
    [action for action in menu.servers_menu.actions() if action.text() == "Add Installed Server…"][0].trigger()
    [action for action in menu.servers_menu.actions() if action.text() == "Remove from List…"][0].trigger()
    flush()
    assert prompts_log.confirm.call_args.args[1].startswith("Remove “")


def test_menu_bar_without_servers_and_notifications(qtbot, fake_service, prompts_log, monkeypatch):
    controller = ServerController(ManagerSettings(), fake_service, ServerRuntime, FakeLoginItem(), InlineExecutor(),
                                  platform="linux")
    window = ManagerWindow(controller)
    qtbot.addWidget(window)
    item = MenuBarItem(controller, window, Mock())
    assert item.status_action.text() == "No Server Configured"
    assert not item.start_action.isEnabled() and not item.database_menu.isEnabled()
    assert not item.keep_awake_action.isVisible() and not window.general.keep_awake.isVisible()
    shown = Mock()
    monkeypatch.setattr(item, "showMessage", shown)
    controller.notification.emit("Title", "Body", False)
    assert shown.call_args.args[:3] == ("Title", "Body", QtWidgets.QSystemTrayIcon.MessageIcon.Information)
    about = Mock()
    monkeypatch.setattr(window_module, "show_about", about)
    item.about_action.trigger()
    assert about.call_args.args[:3] == (window, "SubSpace Server", __version__)
    item.hide()


def test_icons_are_templates_with_state_colours():
    for state in ServerState:
        assert status_icon(state).isMask()
        assert not status_dot(state).isNull()


def flame_pixels(state):
    # Request the 1x pixmap: on a Retina screen the default would be 36x36 and the sample would miss the flame.
    image = status_icon(state).pixmap(QtCore.QSize(18, 18), 1.0).toImage()
    # Below the rocket's nozzle and between its fins, only the exhaust fire is drawn.
    return sum(image.pixelColor(x, y).alpha() > 0 for x in range(6, 12) for y in range(13, 18))


def test_rocket_icon_shows_fire_only_while_the_server_is_active(qapp):
    fire = {state: flame_pixels(state) for state in ServerState}
    assert fire[ServerState.RUNNING] > fire[ServerState.STARTING] == fire[ServerState.STOPPING] > 0
    for state in (ServerState.STOPPED, ServerState.EXTERNAL, ServerState.FAILED):
        assert fire[state] == 0, state


def test_manager_window_help_menu_shows_about(window):
    assert window.about_action.text() == "About SubSpace Server"
    window.about_action.trigger()
    dialog = window.findChild(QtWidgets.QMessageBox, "about_dialog")
    assert dialog.isVisible()
    assert f"SubSpace Server {__version__}" in dialog.text() and "Original author" in dialog.text()
    dialog.accept()
