# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import logging
import zipfile

from PyQt6 import QtCore, QtWidgets
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout
from view.custom_ui_components.remote_client.service_visibility import ServiceVisibility

from plugins.bundle import read_bundle, validate_manifest
from plugins.runtime import PluginTasks

logger = logging.getLogger(__name__)


class PluginInstaller(QtWidgets.QGroupBox):
    registry_changed = QtCore.pyqtSignal(object)
    INSTALL_PERMISSION = ("PluginComponent", "BEGIN_INSTALL")
    REMOVE_PERMISSION = ("PluginComponent", "UNINSTALL_PLUGIN")

    def __init__(self, controller, parent):
        super().__init__("Installable server/client modules", parent)
        self.controller = controller
        self.runtime = controller.plugin_runtime
        self.tasks = PluginTasks(self)
        self.descriptors = {}
        layout = QtWidgets.QVBoxLayout(self)
        self.selection = QtWidgets.QComboBox(self)
        layout.addWidget(self.selection)
        self.status = QtWidgets.QLabel(
            "Install only trusted plugin bundles. Installed code has this application's OS privileges.", self)
        self.status.setWordWrap(True)
        self.status.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        layout.addWidget(self.status)
        buttons = ButtonFlowLayout()
        layout.addLayout(buttons)
        self.refresh_button = QtWidgets.QPushButton("Refresh Installed", self)
        self.install_button = QtWidgets.QPushButton("Install Server + Client", self)
        self.client_button = QtWidgets.QPushButton("Install Client Only", self)
        self.remove_button = QtWidgets.QPushButton("Remove", self)
        for button in (self.refresh_button, self.install_button, self.client_button, self.remove_button):
            buttons.addWidget(button)
        self.refresh_button.clicked.connect(self.refresh)
        self.install_button.clicked.connect(lambda: self.choose_bundle(True))
        self.client_button.clicked.connect(lambda: self.choose_bundle(False))
        self.remove_button.clicked.connect(self.confirm_removal)
        self.selection.currentIndexChanged.connect(self.update_buttons)
        self.services = None
        if self.runtime is not None:
            self.services = ServiceVisibility(controller.available_services, self)
            self.services.bind(self.install_button, self.INSTALL_PERMISSION)
            self.services.bind(self.client_button, self.INSTALL_PERMISSION)
            self.services.bind(self.remove_button, self.REMOVE_PERMISSION)
            self.services.changed.connect(self.update_buttons)
        self.update_buttons()

    def update_buttons(self):
        ready = self.services is not None and not self.tasks.workers
        self.refresh_button.setEnabled(ready)
        for button in (self.install_button, self.client_button):
            button.setEnabled(ready and self.services.allows(self.INSTALL_PERMISSION))
        key = self.selection.currentData()
        self.remove_button.setEnabled(
            ready and self.services.allows(self.REMOVE_PERMISSION)
            and key is not None and any(self.removal_targets(key)))

    def require_management(self, permission):
        if self.services is not None and self.services.allows(permission):
            return True
        self.failed("Super Admin is required to manage plug-in modules.")
        return False

    def run(self, operation, success, failure=None):
        self.status.setText("Working...")
        self.tasks.submit(operation, success, failure or self.failed)
        self.update_buttons()
        for worker in tuple(self.tasks.workers):
            worker.finished.connect(self.update_buttons)

    def refresh(self):
        if self.runtime is None or self.tasks.workers:
            return
        self.run(lambda: self.runtime.client(self.controller.plugin_network).request("GET_PLUGINS"), self.loaded)

    @QtCore.pyqtSlot(object)
    def loaded(self, descriptors):
        if not isinstance(descriptors, list):
            self.failed("Server returned an invalid plugin registry.")
            return
        try:
            for descriptor in descriptors:
                validate_manifest(descriptor)
        except (ValueError, TypeError) as error:
            self.failed(f"Invalid server plugin descriptor: {error}")
            return
        self.descriptors = {item["key"]: item for item in descriptors}
        self.update_selection()
        self.registry_changed.emit(descriptors)
        self.status.setText("Installed modules loaded." if self.selection.count() else "No third-party modules installed.")

    def update_selection(self):
        selected = self.selection.currentData()
        local_keys = self.runtime.registry.local_keys
        self.selection.clear()
        for key in sorted(self.descriptors.keys() | local_keys):
            item = self.descriptors.get(key)
            if item is None:
                label = f"{key} (client only)"
            else:
                state = "removal pending" if item.get("pendingRemoval") else (
                    "active" if item.get("active") else "restart required")
                sides = "server + client" if key in local_keys else "server only"
                label = f"{item['name']} {item['version']} ({sides}; {state})"
            self.selection.addItem(label, key)
        index = self.selection.findData(selected)
        if index != -1:
            self.selection.setCurrentIndex(index)
        self.update_buttons()

    def failed(self, message):
        self.status.setText(message)
        logger.error("Plugin management: %s", message)

    def choose_bundle(self, both):
        if self.runtime is None or self.tasks.workers or not self.require_management(self.INSTALL_PERMISSION):
            return
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Choose trusted plugin installer bundle", "", "SubSpace plugin bundles (*.zip)")
        if not path:
            return
        try:
            manifest = read_bundle(path)
        except (OSError, ValueError, zipfile.BadZipFile) as error:
            self.failed(str(error))
            return
        answer = QtWidgets.QMessageBox.warning(
            self, "Trust plugin code",
            f"Install {manifest['name']} {manifest['version']}?\n"
            "This executes trusted code with application OS privileges after restart.\n"
            + ("The JAR will be installed on the connected server and the Python module on this machine."
               if both else "Only the Python module will be installed on this machine."),
            QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No, QtWidgets.QMessageBox.StandardButton.No)
        if answer != QtWidgets.QMessageBox.StandardButton.Yes or not self.require_management(self.INSTALL_PERMISSION):
            return
        operation = lambda: (
            self.runtime.install(self.controller.plugin_network, path) if both
            else self.runtime.install_client(path))
        replacement = lambda: (
            self.runtime.install(self.controller.plugin_network, path, replace_client=True) if both
            else self.runtime.install_client(path, replace_client=True))
        self.run(operation, self.installed,
                 lambda message: self.install_failed(
                     message, operation, replacement, manifest["key"], path, both))

    def install_failed(self, message, retry, retry_with_client_replacement, key, path, both):
        self.failed(message)
        if not self.services.allows(self.INSTALL_PERMISSION):
            return
        if "upload already in progress" in message.lower():
            answer = QtWidgets.QMessageBox.warning(
                self, "Discard unfinished server upload?",
                f"{message}\n\nDelete unfinished temporary upload data for {key} and retry?",
                QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No, QtWidgets.QMessageBox.StandardButton.No)
            if answer == QtWidgets.QMessageBox.StandardButton.Yes and self.require_management(self.INSTALL_PERMISSION):
                self.run(
                    lambda: self.discard_and_retry(key, path, both),
                    self.installed,
                    lambda error: self.install_failed(
                        error, retry, retry_with_client_replacement, key, path, both))
            return
        if both and "This plugin version is already installed" in message:
            answer = QtWidgets.QMessageBox.warning(
                self, "Server plugin already installed",
                f"{message}\n\nInstall only the matching client module instead? "
                "Existing server code and data will be preserved; replacing the client module deletes its local data.",
                QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No, QtWidgets.QMessageBox.StandardButton.No)
            if answer == QtWidgets.QMessageBox.StandardButton.Yes and self.require_management(self.INSTALL_PERMISSION):
                self.run(lambda: self.runtime.install_client(path, replace_client=True), self.installed)
            return
        if any(detail in message for detail in (
                "Client plugin is already installed", "Client plugin destination already exists",
                "local publication failed")):
            answer = QtWidgets.QMessageBox.warning(
                self, "Replace local client plugin?",
                f"{message}\n\nDelete the existing client plugin and its local data, then retry?",
                QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No, QtWidgets.QMessageBox.StandardButton.No)
            if answer == QtWidgets.QMessageBox.StandardButton.Yes and self.require_management(self.INSTALL_PERMISSION):
                if "local publication failed" in message:
                    self.run(lambda: self.runtime.install_client(path, replace_client=True), self.installed)
                else:
                    self.run(
                        retry_with_client_replacement, self.installed,
                        lambda error: self.install_failed(
                            error, retry, retry_with_client_replacement, key, path, both))

    def discard_and_retry(self, key, path, both):
        result = self.runtime.discard_plugin_uploads(self.controller.plugin_network, key)
        if result["discarded"] == 0:
            raise ValueError("No unfinished upload for this plugin belongs to your account; refresh and retry.")
        if both:
            return self.runtime.install(self.controller.plugin_network, path)
        return self.runtime.install_client(path)

    def installed(self, result):
        self.selection.clear()
        self.status.setText(
            f"Installed {result['plugin']['key']}. Restart the affected server and UI to activate it. "
            "Refresh Installed to update the list.")
        self.controller.get_plugins()

    def removal_targets(self, key):
        descriptor = self.descriptors.get(key)
        return descriptor is not None and not descriptor.get("pendingRemoval"), key in self.runtime.registry.local_keys

    def confirm_removal(self):
        if self.runtime is None or self.tasks.workers or not self.require_management(self.REMOVE_PERMISSION):
            return
        key = self.selection.currentData()
        server, client = self.removal_targets(key)
        if not (server or client):
            self.failed("Select a module with an installed server or client plug-in.")
            return
        targets = {}
        if server and client:
            targets["Server + Client"] = (True, True)
        if server:
            targets["Server Only"] = (True, False)
        if client:
            targets["Client Only"] = (False, True)
        choice, accepted = QtWidgets.QInputDialog.getItem(
            self, "Remove plug-in", f"Remove {key} from:", list(targets), editable=False)
        if not accepted:
            return
        server, client = targets[choice]
        consequences = []
        if server:
            consequences.append("Server code and private data will be permanently deleted at server restart.")
        if client:
            consequences.append("Local code and private data will be permanently deleted. Restart this UI.")
        answer = QtWidgets.QMessageBox.warning(
            self, "Delete plug-in and its data", f"Remove {key} ({choice})?\n" + "\n".join(consequences),
            QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No, QtWidgets.QMessageBox.StandardButton.No)
        if answer == QtWidgets.QMessageBox.StandardButton.Yes and self.require_management(self.REMOVE_PERMISSION):
            logger.info("Removing plug-in %s (%s)", key, choice)
            self.run(lambda: self.runtime.uninstall(self.controller.plugin_network, key, server=server, client=client),
                     lambda _: self.removed(key, server, client))

    def removed(self, key, server, client):
        messages = []
        if server:
            self.descriptors[key]["pendingRemoval"] = True
            messages.append("Server removal scheduled. Restart the server to finish deleting plug-in data.")
            self.controller.get_plugins()
        if client:
            messages.append("Client module removed. Restart the UI.")
        self.update_selection()
        self.status.setText(" ".join(messages))
        logger.info("Plug-in removal completed for %s (server scheduled=%s, client removed=%s)", key, server, client)
