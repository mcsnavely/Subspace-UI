# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import logging

from PyQt6 import QtCore, QtWidgets
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout

from controller.services.file_transfer_client import FileTransferClient, transfer_file
from config import load_config
from model.file_entries_model import FileEntriesModel
from view.custom_ui_components.remote_client.views.files_view import FileTask


class FileUploadReview(QtWidgets.QGroupBox):
    published = QtCore.pyqtSignal()

    def __init__(self, network, parent=None):
        super().__init__("Transfer settings and uploaded files awaiting review", parent)
        self.client = FileTransferClient(network)
        self.worker = None
        layout = QtWidgets.QVBoxLayout(self)
        form = QtWidgets.QFormLayout()
        self.staging_input = QtWidgets.QLineEdit(self)
        self.staging_input.setPlaceholderText("Separate writable server directory")
        self.staging_input.setToolTip(
            "Use an existing writable directory on the server. It cannot be inside or contain the published root.")
        self.chunk_input = QtWidgets.QSpinBox(self)
        self.chunk_input.setRange(1024, 1048576)
        self.chunk_input.setValue(65536)
        form.addRow("Upload staging directory:", self.staging_input)
        form.addRow("Chunk size (bytes):", self.chunk_input)
        layout.addLayout(form)
        settings_row = ButtonFlowLayout()
        self.settings_button = QtWidgets.QPushButton("Save Transfer Settings", self)
        self.refresh_button = QtWidgets.QPushButton("Load Settings / Review Queue", self)
        settings_row.addWidget(self.settings_button)
        settings_row.addWidget(self.refresh_button)
        layout.addLayout(settings_row)
        self.status = QtWidgets.QLabel(self)
        self.status.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.model = FileEntriesModel(self)
        self.table = QtWidgets.QTableView(self)
        self.table.setModel(self.model)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table)
        self.directory_input = QtWidgets.QComboBox(self)
        self.directory_input.setEditable(True)
        self.directory_input.addItem(".")
        form = QtWidgets.QFormLayout()
        form.addRow("Publish into directory (relative to saved root):", self.directory_input)
        layout.addLayout(form)
        row = ButtonFlowLayout()
        self.publish_button = QtWidgets.QPushButton("Approve / Move to Directory", self)
        self.download_button = QtWidgets.QPushButton("Download for Review", self)
        self.delete_button = QtWidgets.QPushButton("Delete Uploaded File", self)
        for button in (self.download_button, self.publish_button, self.delete_button):
            row.addWidget(button)
        layout.addLayout(row)
        self.refresh_button.clicked.connect(self.refresh)
        self.settings_button.clicked.connect(self.save_settings)
        self.publish_button.clicked.connect(self.publish)
        self.download_button.clicked.connect(self.download)
        self.delete_button.clicked.connect(self.delete)
        self.table.selectionModel().selectionChanged.connect(self.update_buttons)
        QtWidgets.QApplication.instance().aboutToQuit.connect(self.shutdown)
        self.update_buttons()

    def update_buttons(self):
        busy = self.worker is not None
        selected = self.table.currentIndex().isValid()
        self.refresh_button.setEnabled(not busy)
        self.settings_button.setEnabled(not busy)
        self.publish_button.setEnabled(not busy and selected)
        self.delete_button.setEnabled(not busy and selected)
        self.download_button.setEnabled(not busy and selected)
        for widget in (self.table, self.directory_input, self.staging_input, self.chunk_input):
            widget.setEnabled(not busy)

    def start(self, operation, success, failure=None):
        if self.worker is not None:
            return
        self.worker = FileTask(lambda task: operation(), self)
        self.worker.succeeded.connect(success)
        self.worker.failed.connect(failure or self.review_failed)
        self.worker.finished.connect(self.finished)
        self.status.setText("Waiting for server...")
        self.update_buttons()
        self.worker.start()

    def review_failed(self, error):
        self.status.setText("File review operation failed: " + error)

    def finished(self):
        self.worker.deleteLater()
        self.worker = None
        self.update_buttons()

    def refresh(self):
        self.start(lambda: (self.request_settings("GET_FILE_TRANSFER_SETTINGS"),
                           self.client.request("GET_PENDING_UPLOADS"),
                           self.client.request("GET_FILE_ENTRIES")), self.show_queue)

    def show_queue(self, result):
        settings, uploads, entries = result
        self.show_settings(settings)
        self.model.replace_entries([{"id": item["id"], "path": item["name"], "type": "file",
                                     "size": item["size"], "description": item["description"]} for item in uploads])
        self.directory_input.clear()
        self.directory_input.addItems([entry["path"] for entry in entries if entry["type"] == "directory"] or ["."])
        self.status.setText(f"{len(uploads)} uploads awaiting review. Unreviewed files are not downloadable.")

    def show_settings(self, settings):
        self.staging_input.setText(settings["stagingRoot"])
        self.chunk_input.setValue(settings["chunkSize"])

    def request_settings(self, action, payload=None):
        settings = self.client.request(action, payload)
        if (not isinstance(settings, dict) or not isinstance(settings.get("stagingRoot"), str)
                or type(settings.get("chunkSize")) is not int or not 1024 <= settings["chunkSize"] <= 1048576):
            raise ValueError("The server returned invalid transfer settings.")
        return settings

    def save_settings(self):
        payload = {"stagingRoot": self.staging_input.text(), "chunkSize": self.chunk_input.value()}
        logging.getLogger(__name__).debug("Requesting upload transfer settings update")
        self.start(lambda: self.request_settings("UPDATE_FILE_TRANSFER_SETTINGS", payload),
                   self.settings_saved, self.settings_failed)

    def settings_saved(self, settings):
        self.show_settings(settings)
        self.status.setText("Transfer settings saved.")
        logging.getLogger(__name__).debug("Server confirmed upload transfer settings update")

    def settings_failed(self, error):
        self.status.setText("Could not save transfer settings: " + error)
        logging.getLogger(__name__).warning("Upload transfer settings update was not confirmed")

    def publish(self):
        row = self.table.currentIndex().row()
        if row < 0:
            return
        payload = {"id": self.model.entries[row]["id"], "directory": self.directory_input.currentText()}
        self.start(lambda: self.client.request("PUBLISH_FILE_UPLOAD", payload), self.published_entry)

    def published_entry(self, result):
        self.remove_selected()
        self.status.setText("Published " + result["path"] + ". Reload the Files catalog to see the new entry.")
        self.published.emit()

    def download(self):
        row = self.table.currentIndex().row()
        if row < 0:
            return
        entry_id = self.model.entries[row]["id"]
        def operation():
            path = load_config().download_path
            if not path.strip():
                raise ValueError("Set files.download_path in application.properties before downloading for review.")
            return transfer_file(self.client, False, path, entry_id, "", self.worker.cancelled,
                                 self.worker.progress.emit, "BEGIN_UPLOAD_REVIEW_DOWNLOAD")
        self.start(operation, self.status.setText)

    def delete(self):
        row = self.table.currentIndex().row()
        if row < 0:
            return
        if QtWidgets.QMessageBox.question(self, "Delete uploaded file",
                "Permanently delete this staged file and its pending metadata?",
                QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No,
                QtWidgets.QMessageBox.StandardButton.No) != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        payload = {"id": self.model.entries[row]["id"]}
        self.start(lambda: self.client.request("DELETE_FILE_UPLOAD", payload), self.deleted_entry)

    def remove_selected(self):
        self.model.removeRow(self.table.currentIndex().row())

    def deleted_entry(self, result):
        self.remove_selected()
        self.status.setText("Uploaded file and metadata deleted.")

    def shutdown(self):
        if self.worker is not None:
            self.worker.cancelled.set()
            self.worker.wait()
