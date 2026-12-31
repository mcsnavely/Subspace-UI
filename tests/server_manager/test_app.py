# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import logging
from pathlib import Path
import subprocess
import sys
from unittest.mock import Mock
import uuid

import pytest
from PyQt6 import QtCore, QtWidgets

import SubSpace_Server_Manager as entry
from server_manager import __version__, macos, paths
from server_manager.service import LoginItem
from utils.legal_notice import COPYRIGHT
from server_manager.settings import ManagerSettings
from server_manager.ui import app as app_module
from server_manager.ui import prompts


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def instance():
    return f"subspace-test-{uuid.uuid4().hex[:8]}"


@pytest.fixture
def manager(qtbot, installed_home, instance, monkeypatch):
    monkeypatch.setattr(app_module.macos, "activate", Mock())
    monkeypatch.setattr(app_module.QtWidgets.QSystemTrayIcon, "isSystemTrayAvailable", lambda: True)
    monkeypatch.setattr(paths.Path, "home", lambda: installed_home.parent)
    application = QtWidgets.QApplication.instance()
    manager = app_module.ServerManagerApplication(application, ManagerSettings(), instance=instance)
    manager.controller.timer.setInterval(60_000)
    yield manager
    manager.controller.shutdown()
    manager.menu_bar.hide()
    manager.server.close()


def test_first_launch_discovers_the_home_installation(manager, installed_home):
    assert manager.controller.target.path == installed_home.resolve()
    manager.start()
    assert manager.menu_bar.isVisible() and not manager.window.isVisible()


def test_second_launch_shows_the_running_instance_window(qtbot, manager, instance):
    assert app_module.notify_running_instance(instance)
    qtbot.waitUntil(manager.window.isVisible, timeout=3000)
    assert not app_module.notify_running_instance(instance + "-missing")


def test_quitting_leaves_servers_running(manager, monkeypatch):
    quit_application = Mock()
    monkeypatch.setattr(manager.application, "quit", quit_application)
    manager.controller.shutdown = Mock()
    manager.quit()
    manager.controller.shutdown.assert_called_once()
    quit_application.assert_called_once()
    assert not manager.server.isListening()


def test_no_servers_or_menu_bar_opens_the_window(qtbot, instance, monkeypatch, tmp_path):
    monkeypatch.setattr(app_module.macos, "activate", Mock())
    monkeypatch.setattr(app_module.QtWidgets.QSystemTrayIcon, "isSystemTrayAvailable", lambda: False)
    monkeypatch.setattr(paths.Path, "home", lambda: tmp_path)
    manager = app_module.ServerManagerApplication(QtWidgets.QApplication.instance(), ManagerSettings(),
                                                  instance=instance)
    manager.start()
    assert manager.window.isVisible() and manager.window.general.state_label.text() == "No server"
    manager.controller.shutdown()
    manager.menu_bar.hide()
    manager.server.close()


def test_main_hands_off_to_a_running_instance(monkeypatch, manager_home):
    monkeypatch.setattr(app_module, "notify_running_instance", lambda name: True)
    monkeypatch.setattr(app_module.QtWidgets, "QApplication", Mock())
    monkeypatch.setattr(app_module, "configure_logging", Mock())
    assert app_module.main() == 0


def test_manager_log_is_written_to_the_manager_home(monkeypatch, manager_home):
    basic_config = Mock()
    monkeypatch.setattr(app_module.logging, "basicConfig", basic_config)
    app_module.configure_logging()
    handlers = basic_config.call_args.kwargs["handlers"]
    try:
        assert handlers[0].baseFilename == str(manager_home / "manager.log")
    finally:
        for handler in handlers:
            handler.close()


def test_main_starts_a_menu_bar_only_app(monkeypatch, manager_home, caplog):
    caplog.set_level(logging.INFO)
    application = Mock()
    application.exec.return_value = 0
    monkeypatch.setattr(app_module.QtWidgets, "QApplication", Mock(return_value=application))
    monkeypatch.setattr(app_module, "notify_running_instance", lambda name: False)
    monkeypatch.setattr(app_module, "configure_logging", Mock())
    menu_bar_only = Mock()
    monkeypatch.setattr(app_module.macos, "set_menu_bar_only", menu_bar_only)
    created = Mock()
    monkeypatch.setattr(app_module, "ServerManagerApplication", created)
    assert app_module.main() == 0
    application.setQuitOnLastWindowClosed.assert_called_once_with(False)
    menu_bar_only.assert_called_once_with(True)
    created.return_value.start.assert_called_once()
    assert f"SubSpace Server menu-bar app {__version__}" in caplog.messages
    assert COPYRIGHT in caplog.messages


def test_entry_prints_version_and_dispatches_modes(monkeypatch, capsys, target):
    assert entry.main(["--version"]) == 0
    assert capsys.readouterr().out.strip() == f"SubSpace Server {__version__}"
    run = Mock(return_value=7)
    monkeypatch.setattr("server_manager.supervisor.run", run)
    monkeypatch.setattr(entry.logging, "basicConfig", Mock())
    assert entry.main(["--run-server", "installed", str(target.path)]) == 7
    assert run.call_args.args[0] == target
    monkeypatch.setattr(app_module, "main", Mock(return_value=3))
    assert entry.main([]) == 3


def test_supervisor_mode_never_imports_qt():
    probe = ("import sys, SubSpace_Server_Manager, server_manager.supervisor, server_manager.service;"
             "print(any(name.startswith('PyQt') for name in sys.modules))")
    output = subprocess.run([sys.executable, "-c", probe], cwd=ROOT, capture_output=True, text=True,
                            check=True).stdout
    assert output.strip() == "False"


def test_manager_paths_follow_platform_conventions(monkeypatch, tmp_path):
    monkeypatch.delenv("SUBSPACE_SERVER_MANAGER_HOME")
    monkeypatch.delenv("SUBSPACE_LAUNCH_AGENTS_DIR")
    monkeypatch.setattr(paths.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(paths.sys, "platform", "darwin")
    assert paths.manager_home() == tmp_path / "Library" / "Application Support" / "SubSpace Server"
    assert paths.launch_agents_dir() == tmp_path / "Library" / "LaunchAgents"
    monkeypatch.setattr(paths.sys, "platform", "linux")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    assert paths.manager_home() == tmp_path / "config" / "subspace-server"
    assert paths.manager_command() == [sys.executable, str(ROOT / "SubSpace_Server_Manager.py")]
    assert paths.application_bundle() is None


def test_frozen_manager_runs_itself_and_finds_its_bundle(monkeypatch, tmp_path):
    executable = tmp_path / "SubSpace Server.app" / "Contents" / "MacOS" / "SubSpace Server"
    executable.parent.mkdir(parents=True)
    executable.write_text("")
    monkeypatch.setattr(paths.sys, "frozen", True, raising=False)
    monkeypatch.setattr(paths.sys, "executable", str(executable))
    assert paths.manager_command() == [str(executable)]
    assert paths.application_bundle() == (tmp_path / "SubSpace Server.app").resolve()
    monkeypatch.setattr(paths.sys, "executable", str(tmp_path / "SubSpace-server-manager"))
    assert paths.application_bundle() is None
    assert LoginItem().path.name == "app.mikoshi.subspace.server-manager.plist"


@pytest.mark.skipif(sys.platform != "darwin", reason="AppKit is macOS-only")
def test_macos_activation_policy_bridge():
    assert macos.set_menu_bar_only(False)
    assert macos.activate()


def test_macos_bridge_is_a_no_op_elsewhere(monkeypatch):
    monkeypatch.setattr(macos.sys, "platform", "linux")
    assert not macos.set_menu_bar_only(True)
    assert not macos.activate()


def test_macos_bridge_reports_call_failures(monkeypatch, caplog):
    if sys.platform != "darwin":
        pytest.skip("AppKit is macOS-only")
    monkeypatch.setattr(macos.ctypes, "CFUNCTYPE", Mock(side_effect=[
        Mock(return_value=Mock(return_value=1)), Mock(return_value=Mock(side_effect=OSError("bad")))]))
    assert not macos.activate()
    assert "Unable to call NSApplication activateIgnoringOtherApps:" in caplog.text


@pytest.mark.parametrize(("function", "arguments", "expected_buttons"), [
    (prompts.confirm, ("Title", "Text", "More", "Do It"), 2),
    (prompts.confirm, ("Title", "Text", "", "Delete", True), 2),
    (prompts.show_error, ("Title", "Text", "More"), 1),
    (prompts.show_information, ("Title", "Text"), 1),
])
def test_prompts_build_native_alerts(qtbot, monkeypatch, function, arguments, expected_buttons):
    boxes = []

    def exec_box(box):
        boxes.append(box)
        return 0

    monkeypatch.setattr(QtWidgets.QMessageBox, "exec", exec_box)
    result = function(None, *arguments)
    assert len(boxes[0].buttons()) == expected_buttons
    if function is prompts.confirm:
        assert result is False


def test_prompt_pickers_and_editors(qtbot, monkeypatch):
    monkeypatch.setattr(QtWidgets.QFileDialog, "getExistingDirectory", Mock(return_value="/tmp"))
    assert prompts.choose_directory(None, "Choose") == "/tmp"
    dialog = QtWidgets.QDialog()
    QtCore.QTimer.singleShot(0, dialog.accept)
    assert prompts.edit(dialog)
