from types import SimpleNamespace
from unittest.mock import Mock

from PyQt5 import QtCore, QtWidgets

from controller.services.session.session_factory import SessionFactory
from plugins.runtime import PluginRuntime
from view.custom_ui_components.admin.plugin_installer import PluginInstaller
from view.custom_ui_components.remote_client.views.plugins_view import PluginsView


def make_view(qtbot, monkeypatch, tmp_path, plugin_bundle):
    runtime = PluginRuntime(tmp_path / "plugins")
    runtime.install_client(plugin_bundle)
    runtime.registry.discover()
    session = SimpleNamespace(id="session", address="localhost", port=1776, network=Mock())
    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda session_id: session)
    view = PluginsView("session", SimpleNamespace(plugin_runtime=runtime))
    qtbot.addWidget(view)
    return view


def test_server_descriptor_automatically_hosts_installed_widget(
        qtbot, monkeypatch, tmp_path, plugin_bundle, plugin_manifest):
    view = make_view(qtbot, monkeypatch, tmp_path, plugin_bundle)
    view.loaded([{**plugin_manifest, "active": True, "id": "10"}])
    widget = view.stack.currentWidget()
    assert widget.label.text() == "Example plugin"
    assert widget.parent() is view.stack
    assert widget.context.session_id == "session"
    assert view.status.text() == ""
    view.loaded([])
    assert view.stack.currentWidget() is view.placeholder
    assert not view.widgets


def test_incompatible_or_missing_descriptor_displays_explicit_error(
        qtbot, monkeypatch, tmp_path, plugin_bundle, plugin_manifest):
    view = make_view(qtbot, monkeypatch, tmp_path, plugin_bundle)
    view.loaded([{**plugin_manifest, "version": "2.0.0", "active": True}])
    assert "versions" in view.status.text()
    view.loaded([{"key": "broken"}])
    assert "invalid plugin requirements" in view.status.text()


def test_admin_install_requires_trust_confirmation(qtbot, tmp_path, monkeypatch, plugin_bundle):
    runtime = PluginRuntime(tmp_path / "plugins")
    runtime.install = Mock(return_value={"plugin": {"key": "example.echo"}, "restartRequired": True})
    controller = SimpleNamespace(plugin_runtime=runtime, plugin_network=Mock(), get_plugins=Mock())
    installer = PluginInstaller(controller, None)
    qtbot.addWidget(installer)
    monkeypatch.setattr(QtWidgets.QFileDialog, "getOpenFileName", lambda *args: (str(plugin_bundle), ""))
    monkeypatch.setattr(QtWidgets.QMessageBox, "warning", lambda *args: QtWidgets.QMessageBox.No)
    installer.choose_bundle(True)
    runtime.install.assert_not_called()
    monkeypatch.setattr(QtWidgets.QMessageBox, "warning", lambda *args: QtWidgets.QMessageBox.Yes)
    installer.choose_bundle(True)
    qtbot.waitUntil(lambda: not installer.tasks.workers)
    runtime.install.assert_called_once_with(controller.plugin_network, str(plugin_bundle))
    assert "Restart" in installer.status.text()


def test_admin_uninstall_requires_delete_confirmation(qtbot, tmp_path, monkeypatch, plugin_manifest):
    runtime = PluginRuntime(tmp_path / "plugins")
    runtime.uninstall = Mock(return_value={"restartRequired": True})
    controller = SimpleNamespace(plugin_runtime=runtime, plugin_network=Mock(), get_plugins=Mock())
    installer = PluginInstaller(controller, None)
    qtbot.addWidget(installer)
    installer.loaded([{**plugin_manifest, "active": True}])
    monkeypatch.setattr(QtWidgets.QMessageBox, "warning", lambda *args: QtWidgets.QMessageBox.No)
    installer.confirm_uninstall()
    runtime.uninstall.assert_not_called()
    monkeypatch.setattr(QtWidgets.QMessageBox, "warning", lambda *args: QtWidgets.QMessageBox.Yes)
    installer.confirm_uninstall()
    qtbot.waitUntil(lambda: not installer.tasks.workers)
    runtime.uninstall.assert_called_once_with(controller.plugin_network, plugin_manifest["key"])


def test_pending_request_can_outlive_deleted_tab_without_destroying_thread(qtbot):
    import threading
    from plugins.runtime import PluginTasks
    gate = threading.Event()
    tab = QtWidgets.QWidget()
    tasks = PluginTasks(tab)
    worker = tasks.submit(lambda: gate.wait(2), lambda result: None, lambda error: None)
    tab.deleteLater()
    QtWidgets.QApplication.sendPostedEvents(None, QtCore.QEvent.DeferredDelete)
    assert worker.isRunning()
    gate.set()
    qtbot.waitUntil(lambda: not tasks.workers)
