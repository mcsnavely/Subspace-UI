# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from types import SimpleNamespace
from unittest.mock import Mock

from PyQt6 import QtCore, QtWidgets

from controller.services.session.session_factory import SessionFactory
from model.available_services_model import AvailableServicesModel
from plugins.runtime import PluginRuntime
from view.custom_ui_components.admin.plugin_installer import PluginInstaller
from view.custom_ui_components.remote_client.views.plugins_view import PluginsView


def management_services():
    model = AvailableServicesModel()
    model.contents = {"availableServices": [
        {"componentName": "PluginComponent", "targetAction": action}
        for action in ("BEGIN_INSTALL", "UNINSTALL_PLUGIN")]}
    return model


def make_installer(qtbot, runtime):
    controller = SimpleNamespace(plugin_runtime=runtime, plugin_network=Mock(), get_plugins=Mock(),
                                 available_services=management_services())
    installer = PluginInstaller(controller, None)
    qtbot.addWidget(installer)
    return installer, controller


def make_view(qtbot, monkeypatch, tmp_path, plugin_bundle):
    runtime = PluginRuntime(tmp_path / "plugins")
    runtime.install_client(plugin_bundle)
    runtime.registry.discover()
    session = SimpleNamespace(id="session", address="localhost", port=1776, network=Mock(),
                              available_services_model=management_services())
    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda session_id: session)
    view = PluginsView("session", SimpleNamespace(plugin_runtime=runtime))
    qtbot.addWidget(view)
    return view


def test_server_plugins_wait_for_explicit_selection(
        qtbot, monkeypatch, tmp_path, plugin_bundle, plugin_manifest):
    view = make_view(qtbot, monkeypatch, tmp_path, plugin_bundle)
    view.loaded([{**plugin_manifest, "active": True, "id": "10"}])
    assert view.selection.currentIndex() == 0
    assert view.selection.currentData() is None
    assert view.selection.itemText(0) == "Select a plugin..."
    assert view.stack.currentWidget() is view.placeholder
    view.selection.setCurrentIndex(1)
    widget = view.stack.currentWidget()
    assert widget.label.text() == "Example plugin"
    assert widget.parent() is view.stack
    assert widget.context.session_id == "session"
    assert view.status.text() == ""
    view.loaded([])
    assert view.stack.currentWidget() is view.placeholder
    assert not view.widgets


def test_client_install_can_confirm_replacement_and_retry(
        qtbot, monkeypatch, tmp_path, plugin_bundle):
    view = make_view(qtbot, monkeypatch, tmp_path, plugin_bundle)
    runtime = view.runtime
    (runtime.registry.directory / "example.echo" / "data").mkdir()
    (runtime.registry.directory / "example.echo" / "data" / "private.db").write_text("private")
    monkeypatch.setattr(QtWidgets.QMessageBox, "warning", lambda *args: QtWidgets.QMessageBox.StandardButton.Yes)

    view.client_install_failed(
        "FileExistsError: Client plugin is already installed.", str(plugin_bundle), "example.echo")

    qtbot.waitUntil(lambda: not view.tasks.workers)
    assert (runtime.registry.directory / "example.echo" / "client" / "echo.py").is_file()
    assert not (runtime.registry.directory / "example.echo" / "data" / "private.db").exists()


def test_client_management_disallows_actions_after_permissions_are_lost(
        qtbot, monkeypatch, tmp_path, plugin_bundle):
    view = make_view(qtbot, monkeypatch, tmp_path, plugin_bundle)
    view.show()
    assert view.install_button.isVisible() and view.uninstall_button.isVisible()
    view.session.available_services_model.contents = {}
    qtbot.waitUntil(lambda: not view.install_button.isVisible() and not view.uninstall_button.isVisible())
    picker = Mock()
    monkeypatch.setattr(QtWidgets.QFileDialog, "getOpenFileName", picker)
    monkeypatch.setattr(QtWidgets.QInputDialog, "getItem", picker)
    view.install_client()
    view.uninstall_client()
    picker.assert_not_called()
    assert "Super Admin" in view.status.text()


def test_admin_install_can_discard_failed_upload_and_retry(
        qtbot, tmp_path, monkeypatch, plugin_manifest, plugin_bundle):
    runtime = PluginRuntime(tmp_path / "plugins")
    runtime.discard_plugin_uploads = Mock(return_value={"discarded": 1})
    runtime.install = Mock(return_value={"plugin": {"key": plugin_manifest["key"]}})
    installer, controller = make_installer(qtbot, runtime)
    monkeypatch.setattr(QtWidgets.QMessageBox, "warning", lambda *args: QtWidgets.QMessageBox.StandardButton.Yes)

    retry = lambda: runtime.install(controller.plugin_network, str(plugin_bundle))
    installer.install_failed(
        "ValueError: Plugin upload already in progress.",
        retry, retry, plugin_manifest["key"], str(plugin_bundle), True)

    qtbot.waitUntil(lambda: not installer.tasks.workers)
    runtime.discard_plugin_uploads.assert_called_once_with(controller.plugin_network, plugin_manifest["key"])
    runtime.install.assert_called_once_with(controller.plugin_network, str(plugin_bundle))


def test_admin_install_can_fall_back_to_client_only_after_server_duplicate(
        qtbot, tmp_path, monkeypatch, plugin_manifest, plugin_bundle):
    runtime = PluginRuntime(tmp_path / "plugins")
    runtime.install = Mock()
    runtime.install_client = Mock(return_value={"plugin": plugin_manifest, "restartRequired": True})
    installer, _ = make_installer(qtbot, runtime)
    monkeypatch.setattr(QtWidgets.QMessageBox, "warning", lambda *args: QtWidgets.QMessageBox.StandardButton.Yes)

    installer.install_failed(
        "ValueError: This plugin version is already installed.",
        Mock(), Mock(), plugin_manifest["key"], str(plugin_bundle), True)

    qtbot.waitUntil(lambda: not installer.tasks.workers)
    runtime.install.assert_not_called()
    runtime.install_client.assert_called_once_with(str(plugin_bundle), replace_client=True)


def test_incompatible_or_missing_descriptor_displays_explicit_error(
        qtbot, monkeypatch, tmp_path, plugin_bundle, plugin_manifest):
    view = make_view(qtbot, monkeypatch, tmp_path, plugin_bundle)
    view.loaded([{**plugin_manifest, "version": "2.0.0", "active": True}])
    view.selection.setCurrentIndex(1)
    assert "versions" in view.status.text()
    view.loaded([{"key": "broken"}])
    assert "invalid plugin requirements" in view.status.text()


def test_admin_install_requires_trust_confirmation(qtbot, tmp_path, monkeypatch, plugin_bundle):
    runtime = PluginRuntime(tmp_path / "plugins")
    runtime.install = Mock(return_value={"plugin": {"key": "example.echo"}, "restartRequired": True})
    installer, controller = make_installer(qtbot, runtime)
    monkeypatch.setattr(QtWidgets.QFileDialog, "getOpenFileName", lambda *args: (str(plugin_bundle), ""))
    monkeypatch.setattr(QtWidgets.QMessageBox, "warning", lambda *args: QtWidgets.QMessageBox.StandardButton.No)
    installer.choose_bundle(True)
    runtime.install.assert_not_called()
    monkeypatch.setattr(QtWidgets.QMessageBox, "warning", lambda *args: QtWidgets.QMessageBox.StandardButton.Yes)
    installer.choose_bundle(True)
    qtbot.waitUntil(lambda: not installer.tasks.workers)
    runtime.install.assert_called_once_with(controller.plugin_network, str(plugin_bundle))
    assert "Restart" in installer.status.text()


def test_admin_removal_requires_confirmation_and_can_list_a_local_only_module(
        qtbot, tmp_path, monkeypatch, plugin_manifest, plugin_bundle):
    runtime = PluginRuntime(tmp_path / "plugins")
    runtime.install_client(plugin_bundle)
    server_client = Mock()
    runtime.client = Mock(return_value=server_client)
    installer, _ = make_installer(qtbot, runtime)
    installer.loaded([])
    assert installer.selection.currentData() == plugin_manifest["key"]
    choose = Mock(return_value=("Client Only", True))
    monkeypatch.setattr(QtWidgets.QInputDialog, "getItem", choose)
    monkeypatch.setattr(QtWidgets.QMessageBox, "warning", lambda *args: QtWidgets.QMessageBox.StandardButton.No)
    installer.confirm_removal()
    assert choose.call_args.args[3] == ["Client Only"]
    assert (runtime.registry.directory / plugin_manifest["key"]).is_dir()
    monkeypatch.setattr(QtWidgets.QMessageBox, "warning", lambda *args: QtWidgets.QMessageBox.StandardButton.Yes)
    installer.confirm_removal()
    qtbot.waitUntil(lambda: not installer.tasks.workers)
    server_client.request.assert_not_called()
    assert "Client module removed" in installer.status.text()
    assert not (runtime.registry.directory / plugin_manifest["key"]).exists()


def test_pending_request_can_outlive_deleted_tab_without_destroying_thread(qtbot):
    import threading
    from plugins.runtime import PluginTasks
    gate = threading.Event()
    tab = QtWidgets.QWidget()
    tasks = PluginTasks(tab)
    worker = tasks.submit(lambda: gate.wait(2), lambda result: None, lambda error: None)
    tab.deleteLater()
    QtWidgets.QApplication.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
    assert worker.isRunning()
    gate.set()
    qtbot.waitUntil(lambda: not tasks.workers)
