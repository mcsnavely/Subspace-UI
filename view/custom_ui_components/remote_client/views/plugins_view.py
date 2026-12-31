# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import logging
import zipfile

from PyQt6 import QtCore, QtWidgets

from plugins.runtime import PluginContext, PluginTasks
from plugins.bundle import read_bundle, validate_manifest
from view.custom_ui_components.remote_client.views.base_view import BaseView
from view.custom_ui_components.remote_client.service_visibility import ServiceVisibility
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout


class PluginsView(BaseView):
    INSTALL_PERMISSION = ("PluginComponent", "BEGIN_INSTALL")
    REMOVE_PERMISSION = ("PluginComponent", "UNINSTALL_PLUGIN")

    def __init__(self, session_id, client_controller):
        super().__init__(session_id, client_controller)
        self.runtime = client_controller.plugin_runtime
        self.tasks = PluginTasks(self)
        self.contexts = {}
        self.descriptors = []
        layout = QtWidgets.QVBoxLayout(self)
        self.selection = QtWidgets.QComboBox(self)
        self.selection.addItem("Select a plugin...", None)
        self.selection.currentIndexChanged.connect(self.select_plugin)
        layout.addWidget(self.selection)
        self.status = QtWidgets.QLabel(self)
        self.status.setWordWrap(True)
        self.status.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        layout.addWidget(self.status)
        self.stack = QtWidgets.QStackedWidget(self)
        layout.addWidget(self.stack, 1)
        self.placeholder = QtWidgets.QWidget(self.stack)
        self.stack.addWidget(self.placeholder)
        self.widgets = {}
        actions = ButtonFlowLayout()
        layout.addLayout(actions)
        self.refresh_button = QtWidgets.QPushButton("Refresh Plug-ins", self)
        self.refresh_button.clicked.connect(self.refresh)
        actions.addWidget(self.refresh_button)
        self.install_button = QtWidgets.QPushButton("Install Client Module", self)
        self.install_button.clicked.connect(self.install_client)
        actions.addWidget(self.install_button)
        self.uninstall_button = QtWidgets.QPushButton("Uninstall Client Module", self)
        self.uninstall_button.clicked.connect(self.uninstall_client)
        actions.addWidget(self.uninstall_button)
        self.services = ServiceVisibility(self.session.available_services_model, self)
        self.services.bind(self.install_button, self.INSTALL_PERMISSION)
        self.services.bind(self.uninstall_button, self.REMOVE_PERMISSION)
        self.services.changed.connect(self.update_management_buttons)
        self.update_management_buttons()

    def update_management_buttons(self):
        self.install_button.setEnabled(self.runtime is not None and self.services.allows(self.INSTALL_PERMISSION))
        self.uninstall_button.setEnabled(self.runtime is not None and self.services.allows(self.REMOVE_PERMISSION))

    def require_management(self, permission):
        if self.services.allows(permission):
            return True
        self.failed("Super Admin is required to manage local client modules.")
        return False

    def install_client(self):
        if self.runtime is None or self.tasks.workers or not self.require_management(self.INSTALL_PERMISSION):
            return
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Choose trusted plugin bundle", "", "SubSpace plugin bundles (*.zip)")
        if not path:
            return
        try:
            manifest = read_bundle(path)
        except (ValueError, OSError, zipfile.BadZipFile) as error:
            self.failed(str(error))
            return
        if QtWidgets.QMessageBox.warning(
                self, "Trust client plugin",
                f"Install {manifest['name']} {manifest['version']} on this machine only?\n"
                "This code has your application's OS privileges. Restart the UI afterward.",
                QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No,
                QtWidgets.QMessageBox.StandardButton.No) != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        if self.require_management(self.INSTALL_PERMISSION):
            self.tasks.submit(lambda: self.runtime.install_client(path),
                              self.client_installed,
                              lambda message: self.client_install_failed(message, path, manifest["key"]))

    def client_install_failed(self, message, path, key):
        self.failed(message)
        if not any(detail in message for detail in (
                "Client plugin is already installed", "Client plugin destination already exists")):
            return
        if not self.require_management(self.INSTALL_PERMISSION):
            return
        answer = QtWidgets.QMessageBox.warning(
            self, "Replace local client plugin?",
            f"{message}\n\nDelete {key} and its local data, then retry the installation?",
            QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No, QtWidgets.QMessageBox.StandardButton.No)
        if answer == QtWidgets.QMessageBox.StandardButton.Yes and self.require_management(self.INSTALL_PERMISSION):
            self.tasks.submit(lambda: self.runtime.install_client(path, replace_client=True),
                              self.client_installed, self.failed)

    def uninstall_client(self):
        if self.runtime is None or self.tasks.workers or not self.require_management(self.REMOVE_PERMISSION):
            return
        keys = sorted(self.runtime.registry.local_keys)
        if not keys:
            self.status.setText("No local client modules are installed.")
            return
        key, accepted = QtWidgets.QInputDialog.getItem(
            self, "Uninstall local module", "Installed client plugin:", keys, editable=False)
        if not accepted:
            return
        answer = QtWidgets.QMessageBox.warning(
            self, "Delete local plugin data",
            f"Remove {key} and permanently delete its local data?\n"
            "This does not remove the server plugin. Restart the UI afterward.",
            QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No, QtWidgets.QMessageBox.StandardButton.No)
        if answer == QtWidgets.QMessageBox.StandardButton.Yes and self.require_management(self.REMOVE_PERMISSION):
            self.tasks.submit(lambda: self.runtime.registry.uninstall(key),
                              self.client_uninstalled, self.failed)

    @QtCore.pyqtSlot(object)
    def client_installed(self, result):
        self.status.setText("Client plugin installed; restart the UI.")

    @QtCore.pyqtSlot(object)
    def client_uninstalled(self, result):
        self.stack.setCurrentWidget(self.placeholder)
        self.status.setText("Client plugin removed; restart the UI.")

    def refresh(self):
        if self.tasks.workers:
            return
        if self.runtime is None:
            self.failed("Plugin runtime is not configured.")
            return
        self.refresh_button.setEnabled(False)
        self.status.setText("Loading server plugin requirements...")
        self.tasks.submit(lambda: self.runtime.client(self.session.network).request("GET_PLUGINS"),
                          self.loaded, self.failed)

    @QtCore.pyqtSlot(object)
    def loaded(self, descriptors):
        self.refresh_button.setEnabled(True)
        if not isinstance(descriptors, list) or any(not isinstance(item, dict) for item in descriptors):
            self.failed("Server returned an invalid plugin descriptor list.")
            return
        self.descriptors = descriptors
        try:
            for descriptor in descriptors:
                validate_manifest(descriptor)
        except (ValueError, TypeError) as error:
            self.failed(f"Server returned invalid plugin requirements: {error}")
            return
        allowed = {item["key"] for item in descriptors}
        for key in tuple(self.widgets):
            if key not in allowed:
                widget = self.widgets.pop(key)
                widget.hide()
                self.stack.removeWidget(widget)
                widget.deleteLater()
                self.contexts.pop(key, None)
        self.selection.blockSignals(True)
        self.selection.clear()
        self.selection.addItem("Select a plugin...", None)
        for descriptor in descriptors:
            self.selection.addItem(descriptor.get("name", descriptor["key"]), descriptor)
        self.selection.blockSignals(False)
        self.selection.setCurrentIndex(0)
        self.stack.setCurrentWidget(self.placeholder)
        if not descriptors:
            self.status.setText("No server plugins are available to your roles.")
        else:
            self.status.clear()

    @QtCore.pyqtSlot(str)
    def failed(self, message):
        self.refresh_button.setEnabled(True)
        self.status.setText(message)
        logging.getLogger(__name__).error("Plugins view: %s", message)
        self.stack.setCurrentWidget(self.placeholder)

    def select_plugin(self, index):
        descriptor = self.selection.itemData(index)
        if descriptor is None:
            self.stack.setCurrentWidget(self.placeholder)
            return
        try:
            widget_class = self.runtime.registry.resolve(descriptor)
            key = descriptor["key"]
            if key not in self.widgets:
                context = PluginContext(self.session, descriptor, self.runtime.registry, self)
                context.error.connect(self.plugin_failed)
                widget = widget_class(context, self.stack)
                if widget.parent() is not self.stack:
                    widget.setParent(self.stack)
                self.contexts[key] = context
                self.widgets[key] = widget
                self.stack.addWidget(widget)
            self.stack.setCurrentWidget(self.widgets[key])
            self.status.setText("")
        except Exception as error:
            logging.getLogger(__name__).exception("Plugin UI could not be contained")
            self.failed(f"Plugin UI unavailable: {error}")

    @QtCore.pyqtSlot(str, str)
    def plugin_failed(self, action, message):
        self.status.setText(f"{action}: {message}")
