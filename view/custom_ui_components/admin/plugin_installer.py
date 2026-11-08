import logging
import zipfile

from PyQt5 import QtCore, QtWidgets
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout

from plugins.bundle import read_bundle, validate_manifest
from plugins.runtime import PluginTasks


class PluginInstaller(QtWidgets.QGroupBox):
    registry_changed = QtCore.pyqtSignal(object)

    def __init__(self, controller, parent):
        super().__init__("Installable server/client modules", parent)
        self.controller = controller
        self.runtime = controller.plugin_runtime
        self.tasks = PluginTasks(self)
        layout = QtWidgets.QVBoxLayout(self)
        self.selection = QtWidgets.QComboBox(self)
        layout.addWidget(self.selection)
        self.status = QtWidgets.QLabel(
            "Install only trusted plugin bundles. Installed code has this application's OS privileges.", self)
        self.status.setWordWrap(True)
        self.status.setTextFormat(QtCore.Qt.PlainText)
        layout.addWidget(self.status)
        buttons = ButtonFlowLayout()
        layout.addLayout(buttons)
        self.refresh_button = QtWidgets.QPushButton("Refresh Installed", self)
        self.install_button = QtWidgets.QPushButton("Install Server + Client", self)
        self.client_button = QtWidgets.QPushButton("Install Client Only", self)
        self.uninstall_button = QtWidgets.QPushButton("Uninstall Server + Client", self)
        for button in (self.refresh_button, self.install_button, self.client_button, self.uninstall_button):
            buttons.addWidget(button)
        self.refresh_button.clicked.connect(self.refresh)
        self.install_button.clicked.connect(lambda: self.choose_bundle(True))
        self.client_button.clicked.connect(lambda: self.choose_bundle(False))
        self.uninstall_button.clicked.connect(self.confirm_uninstall)
        self.selection.currentIndexChanged.connect(self.update_buttons)
        self.update_buttons()

    def update_buttons(self):
        busy = bool(self.tasks.workers)
        for button in (self.refresh_button, self.install_button, self.client_button):
            button.setEnabled(self.runtime is not None and not busy)
        self.uninstall_button.setEnabled(
            self.runtime is not None and not busy and self.selection.currentData() is not None)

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
        self.selection.clear()
        for item in descriptors:
            state = "removal pending" if item.get("pendingRemoval") else (
                "active" if item.get("active") else "restart required")
            self.selection.addItem(f"{item['name']} {item['version']} ({state})", item)
        self.registry_changed.emit(descriptors)
        self.status.setText("Installed modules loaded." if descriptors else "No third-party modules installed.")

    def failed(self, message):
        self.status.setText(message)
        logging.getLogger(__name__).error("Plugin installation: %s", message)

    def choose_bundle(self, both):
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
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No, QtWidgets.QMessageBox.No)
        if answer != QtWidgets.QMessageBox.Yes:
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
        if "upload already in progress" in message.lower():
            answer = QtWidgets.QMessageBox.warning(
                self, "Discard unfinished server upload?",
                f"{message}\n\nDelete unfinished temporary upload data for {key} and retry?",
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No, QtWidgets.QMessageBox.No)
            if answer == QtWidgets.QMessageBox.Yes:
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
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No, QtWidgets.QMessageBox.No)
            if answer == QtWidgets.QMessageBox.Yes:
                self.run(lambda: self.runtime.install_client(path, replace_client=True), self.installed)
            return
        if any(detail in message for detail in (
                "Client plugin is already installed", "Client plugin destination already exists",
                "local publication failed")):
            answer = QtWidgets.QMessageBox.warning(
                self, "Replace local client plugin?",
                f"{message}\n\nDelete the existing client plugin and its local data, then retry?",
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No, QtWidgets.QMessageBox.No)
            if answer == QtWidgets.QMessageBox.Yes:
                retry = (lambda: self.runtime.install_client(path, replace_client=True)
                         if "local publication failed" in message else retry_with_client_replacement)
                self.run(retry, self.installed)

    def discard_and_retry(self, key, path, both):
        result = self.runtime.discard_plugin_uploads(self.controller.plugin_network, key)
        if result["discarded"] == 0:
            raise ValueError("No unfinished upload for this plugin belongs to your account; refresh and retry.")
        if both:
            return self.runtime.install(self.controller.plugin_network, path)
        return self.runtime.install_client(path)

    def installed(self, result):
        self.status.setText(
            f"Installed {result['plugin']['key']}. Restart the affected server and UI to activate it.")
        self.controller.get_plugins()

    def confirm_uninstall(self):
        descriptor = self.selection.currentData()
        if descriptor is None:
            return
        key = descriptor["key"]
        answer = QtWidgets.QMessageBox.warning(
            self, "Delete plugin and its data",
            f"Uninstall {key} from this server and this client?\n"
            "Its private properties, resources, and database will be permanently deleted.\n"
            "Server deletion is completed at restart; restart the UI too. Other clients must uninstall separately.",
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No, QtWidgets.QMessageBox.No)
        if answer == QtWidgets.QMessageBox.Yes:
            self.run(lambda: self.runtime.uninstall(self.controller.plugin_network, key), self.uninstalled)

    def uninstalled(self, result):
        self.status.setText("Uninstall scheduled. Restart the server and UI to finish deleting plugin data.")
        self.controller.get_plugins()
