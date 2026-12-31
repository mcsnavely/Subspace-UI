# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import threading
from posixpath import basename, dirname

from PyQt6 import QtCore, QtWidgets

from config import load_config
from controller.services.file_transfer_client import FileTransferClient, transfer_file
from model.file_entries_model import FileEntriesModel
from utils.file_catalog import validate_file_configuration
from view.custom_ui_components.remote_client.views.base_view import BaseView
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout


class FileTask(QtCore.QThread):
    succeeded = QtCore.pyqtSignal(object)
    failed = QtCore.pyqtSignal(str)
    progress = QtCore.pyqtSignal(int)

    def __init__(self, operation, parent):
        super().__init__(parent)
        self.operation = operation
        self.cancelled = threading.Event()

    def run(self):
        try:
            self.succeeded.emit(self.operation(self))
        except (OSError, ValueError, TypeError, KeyError, RuntimeError) as error:
            self.failed.emit(str(error))


class DirectoryEntriesModel(FileEntriesModel):
    HEADERS = ("Name", "Type", "Size", "Description")

    def data(self, index, role=QtCore.Qt.ItemDataRole.DisplayRole):
        if index.isValid() and index.column() == 0:
            if role == QtCore.Qt.ItemDataRole.DisplayRole:
                return basename(self.entries[index.row()]["path"])
            if role == QtCore.Qt.ItemDataRole.ToolTipRole:
                return self.entries[index.row()]["path"]
        return super().data(index, role)


class FilesView(BaseView):
    def __init__(self, session_id, client_controller):
        super().__init__(session_id, client_controller)
        self.setObjectName("client_files_view")
        self.client = FileTransferClient(self.session.network)
        self.worker = None
        self.current_directory = "."
        self.directory_children = {".": []}
        layout = QtWidgets.QVBoxLayout(self)
        navigation = QtWidgets.QHBoxLayout()
        self.up_button = QtWidgets.QPushButton("Up", self)
        self.up_button.clicked.connect(self.go_up)
        navigation.addWidget(self.up_button)
        self.directory_label = QtWidgets.QLabel("/", self)
        self.directory_label.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        navigation.addWidget(self.directory_label, 1)
        layout.addLayout(navigation)
        self.model = DirectoryEntriesModel(self)
        self.table = QtWidgets.QTableView(self)
        self.table.setModel(self.model)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 240)
        layout.addWidget(self.table)
        buttons = ButtonFlowLayout()
        self.refresh_button = QtWidgets.QPushButton("Refresh", self)
        self.download_button = QtWidgets.QPushButton("Download Selected File", self)
        self.upload_button = QtWidgets.QPushButton("Upload File...", self)
        self.cancel_button = QtWidgets.QPushButton("Cancel Transfer", self)
        for button in (self.refresh_button, self.download_button, self.upload_button, self.cancel_button):
            buttons.addWidget(button)
        layout.addLayout(buttons)
        self.progress = QtWidgets.QProgressBar(self)
        layout.addWidget(self.progress)
        self.status = QtWidgets.QLabel("Open Files to load the server catalog.", self)
        self.status.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.refresh_button.clicked.connect(self.refresh)
        self.download_button.clicked.connect(self.download)
        self.upload_button.clicked.connect(self.upload)
        self.cancel_button.clicked.connect(self.cancel)
        self.table.selectionModel().selectionChanged.connect(self.update_buttons)
        self.table.doubleClicked.connect(self.open_directory)
        self.session.network_status_model.network_status_model_changed.connect(
            self.connection_changed, QtCore.Qt.ConnectionType.QueuedConnection)
        self.session.available_services_model.available_services_model_changed.connect(self.update_buttons)
        QtWidgets.QApplication.instance().aboutToQuit.connect(self.shutdown)
        self.update_buttons()

    def connection_changed(self):
        if not self.session.network_status_model.connected:
            self.cancel()
        self.update_buttons()

    def update_buttons(self):
        busy = self.worker is not None
        connected = self.session.network_status_model.connected is True
        actions = {service["targetAction"] for service in
                   self.session.available_services_model.contents.get("availableServices", [])
                   if service.get("componentName") == "FileComponent"}
        row = self.table.currentIndex().row()
        selected_file = 0 <= row < self.model.rowCount() and self.model.entries[row]["type"] == "file"
        self.refresh_button.setEnabled(connected and not busy)
        self.upload_button.setEnabled(connected and not busy and "BEGIN_FILE_UPLOAD" in actions)
        self.download_button.setEnabled(connected and not busy and selected_file and "BEGIN_FILE_DOWNLOAD" in actions)
        self.cancel_button.setEnabled(busy)
        self.up_button.setEnabled(connected and not busy and self.current_directory != ".")

    def start_task(self, operation, success):
        if self.worker is not None:
            return
        worker = FileTask(operation, self)
        self.worker = worker
        worker.succeeded.connect(success)
        worker.failed.connect(lambda error: self.status.setText("File operation failed: " + error))
        worker.progress.connect(self.progress.setValue)
        worker.finished.connect(self.task_finished)
        self.progress.setValue(0)
        self.update_buttons()
        worker.start()

    def task_finished(self):
        self.worker.deleteLater()
        self.worker = None
        self.update_buttons()

    def refresh(self):
        if self.worker is not None:
            return
        self.model.replace_entries([])
        self.update_buttons()
        self.status.setText("Loading files...")
        self.start_task(lambda task: validate_file_configuration({
            "root": "", "excludeRegex": "", "entries": self.client.request("GET_FILE_ENTRIES")})["entries"],
                        self.show_entries)

    def show_entries(self, entries):
        by_path = {entry["path"]: entry for entry in entries}
        # Manually edited catalogs can omit parent metadata; retain navigation to their files.
        for path in list(by_path):
            parent = dirname(path)
            while parent and parent not in by_path:
                by_path[parent] = {"id": 0, "path": parent, "type": "directory",
                                   "size": None, "description": ""}
                parent = dirname(parent)
        self.directory_children = {".": []}
        for path, entry in by_path.items():
            if path == ".":
                continue
            self.directory_children.setdefault(dirname(path) or ".", []).append(entry)
            if entry["type"] == "directory":
                self.directory_children.setdefault(path, [])
        if self.current_directory not in self.directory_children:
            self.current_directory = "."
        self.show_directory()

    def show_directory(self):
        self.model.replace_entries(self.directory_children[self.current_directory])
        self.directory_label.setText("/" if self.current_directory == "." else "/" + self.current_directory)
        self.status.setText(
            f"{self.model.rowCount()} entries in this directory. Double-click a directory to open it.")
        self.update_buttons()

    def open_directory(self, index):
        if self.worker is not None or not index.isValid():
            return
        entry = self.model.entries[index.row()]
        if entry["type"] == "directory":
            self.current_directory = entry["path"]
            self.show_directory()

    def go_up(self):
        if self.worker is None and self.current_directory != ".":
            self.current_directory = dirname(self.current_directory) or "."
            self.show_directory()

    def download(self):
        row = self.table.currentIndex().row()
        if row < 0 or self.model.entries[row]["type"] != "file":
            return
        try:
            directory = load_config().download_path
            if not directory.strip():
                raise ValueError("Set files.download_path in application.properties before downloading.")
        except (OSError, ValueError) as error:
            self.status.setText(str(error))
            return
        self.status.setText("Downloading...")
        self.start_task(lambda task: transfer_file(self.client, False, directory,
                        self.model.entries[row]["id"], "", task.cancelled, task.progress.emit),
                        self.status.setText)

    def upload(self):
        dialog = UploadFileDialog(self)
        if dialog.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            return
        path = dialog.path_input.text()
        description = dialog.description_input.toPlainText()
        self.status.setText("Uploading...")
        self.start_task(lambda task: transfer_file(self.client, True, path, 0, description,
                        task.cancelled, task.progress.emit), self.status.setText)

    def cancel(self):
        if self.worker is not None:
            self.worker.cancelled.set()

    def shutdown(self):
        self.cancel()
        if self.worker is not None:
            self.worker.wait()


class UploadFileDialog(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Upload file for admin review")
        layout = QtWidgets.QFormLayout(self)
        row = QtWidgets.QHBoxLayout()
        self.path_input = QtWidgets.QLineEdit(self)
        browse = QtWidgets.QPushButton("Choose Local File...", self)
        browse.clicked.connect(self.browse)
        row.addWidget(self.path_input)
        row.addWidget(browse)
        layout.addRow("Local file:", row)
        self.description_input = QtWidgets.QPlainTextEdit(self)
        layout.addRow("Description (optional):", self.description_input)
        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok | QtWidgets.QDialogButtonBox.StandardButton.Cancel, self)
        buttons.button(QtWidgets.QDialogButtonBox.StandardButton.Ok).setText("Upload")
        buttons.button(QtWidgets.QDialogButtonBox.StandardButton.Ok).setEnabled(False)
        self.path_input.textChanged.connect(
            lambda text: buttons.button(QtWidgets.QDialogButtonBox.StandardButton.Ok).setEnabled(bool(text.strip())))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def browse(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Choose local file to upload")
        if path:
            self.path_input.setText(path)
