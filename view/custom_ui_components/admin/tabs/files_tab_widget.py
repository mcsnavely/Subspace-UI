# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import re
from copy import deepcopy

from PyQt6 import QtCore, QtWidgets

from utils.file_catalog import validate_file_configuration
from model.file_entries_model import FileEntriesModel
from view.custom_ui_components.admin.file_edit_dialog import FileEditDialog
from view.custom_ui_components.admin.file_upload_review import FileUploadReview
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout
from view.custom_ui_components.custom_ui_controls.compact_layout import compact_layout


class FilesTab(QtWidgets.QWidget):
    def __init__(self, tab_widget, admin_controller):
        super().__init__()
        self.controller = admin_controller
        self.scanning = False
        self.loaded = False
        self.busy = False
        self.saved_configuration = None
        self.import_preview = False
        self.request_timer = QtCore.QTimer(self)
        self.request_timer.setSingleShot(True)
        self.request_timer.setInterval(15000)
        self.request_timer.timeout.connect(self.request_timed_out)
        self.setObjectName("files_tab")
        tab_widget.addTab(self, "Files")
        layout = QtWidgets.QVBoxLayout(self)
        explanation = QtWidgets.QLabel(
            "Import scans the server for a preview; Save publishes the displayed rows, not a new scan.\n"
            "Exclude regex uses Java syntax (e.g. \\.tmp$) on root-relative paths using '/'. "
            "Excluded directories skip their subtree. Symbolic links and special files are not imported.", self)
        explanation.setWordWrap(True)
        layout.addWidget(explanation)

        form = QtWidgets.QFormLayout()
        self.root_input = QtWidgets.QLineEdit(self)
        self.root_input.setPlaceholderText("Directory path on the server")
        form.addRow("Server root directory:", self.root_input)
        self.exclude_input = QtWidgets.QLineEdit(self)
        form.addRow("Exclude regex:", self.exclude_input)
        layout.addLayout(form)

        buttons = ButtonFlowLayout()
        self.import_button = QtWidgets.QPushButton("Import / Replace Catalog", self)
        self.import_button.clicked.connect(self.import_catalog)
        self.save_button = QtWidgets.QPushButton("Submit / Save Changes", self)
        self.save_button.clicked.connect(self.save_changes)
        self.reload_button = QtWidgets.QPushButton("Reload", self)
        self.reload_button.clicked.connect(self.reload)
        self.help_button = QtWidgets.QPushButton("?", self)
        self.help_button.setAccessibleName("Files help")
        self.help_button.setToolTip("How to import a directory and process uploads")
        radius = (self.help_button.fontMetrics().height() + 7) // 2
        self.help_button.setFixedSize(2 * radius, 2 * radius)
        self.help_button.setStyleSheet(f"""
            QPushButton {{
                background-color: #add8e6;
                color: #152c3b;
                border: 1px solid #7397a8;
                border-radius: {radius}px;
                padding: 0;
            }}
            QPushButton:hover {{ background-color: #bfe6f3; }}
            QPushButton:pressed {{ background-color: #93c5d8; }}
            QPushButton:focus {{ border-color: #254c70; }}
        """)
        self.help_button.clicked.connect(self.show_help)
        for button in (self.import_button, self.save_button, self.reload_button, self.help_button):
            buttons.addWidget(button)
        layout.addLayout(buttons)

        entry_buttons = ButtonFlowLayout()
        self.new_entry_button = QtWidgets.QPushButton("New Entry", self)
        self.new_entry_button.clicked.connect(self.new_entry)
        self.save_entry_button = QtWidgets.QPushButton("Save Selected Entry", self)
        self.save_entry_button.clicked.connect(self.save_entry)
        self.delete_entry_button = QtWidgets.QPushButton("Delete Selected Entry", self)
        self.delete_entry_button.clicked.connect(self.delete_entry)
        self.delete_configuration_button = QtWidgets.QPushButton("Delete Configuration", self)
        self.delete_configuration_button.clicked.connect(self.delete_configuration)
        self.compact_button = QtWidgets.QPushButton("Compact", self)
        self.compact_button.clicked.connect(self.compact)
        for button in (self.new_entry_button, self.save_entry_button,
                       self.delete_entry_button, self.delete_configuration_button, self.compact_button):
            entry_buttons.addWidget(button)
        layout.addLayout(entry_buttons)

        self.entries_model = FileEntriesModel(self)
        self.table = QtWidgets.QTableView(self)
        self.table.setModel(self.entries_model)
        self.entries_model.dataChanged.connect(self.update_entry_buttons)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.table.selectionModel().selectionChanged.connect(self.update_entry_buttons)
        self.table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.Interactive)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 230)
        self.table.setColumnWidth(1, 85)
        self.table.setColumnWidth(2, 95)
        layout.addWidget(self.table, 1)
        self.status_label = QtWidgets.QLabel(self)
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        self.upload_review = FileUploadReview(self.controller.files_network, self)
        layout.addWidget(self.upload_review)
        self.controller.file_configuration_received.connect(self.configuration_received)
        self.controller.file_configuration_save_completed.connect(self.save_completed)
        self.controller.file_directory_scan_completed.connect(self.import_completed)
        self.controller.file_compaction_completed.connect(self.compaction_completed)
        self.reload()
        compact_layout(self)

    def show_help(self):
        dialog = QtWidgets.QDialog(self)
        dialog.setAttribute(QtCore.Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.setWindowTitle("Admin Files Help")
        layout = QtWidgets.QVBoxLayout(dialog)
        instructions = QtWidgets.QTextBrowser(dialog)
        instructions.setHtml(
            "<h3>Import a directory</h3>"
            "<ol>"
            "<li>Enter the <b>Server root directory</b> on the connected server. Start with "
            "<b>Exclude regex</b> blank; if needed, use a Java pattern such as <code>\\.tmp$</code>.</li>"
            "<li>Click <b>Import / Replace Catalog</b> and review the unsaved preview. If no files appear, "
            "check the path and retry with the regex blank.</li>"
            "<li>Click <b>Submit / Save Changes</b> to publish the displayed rows, then refresh "
            "<b>Client &gt; Files</b>. Save does not scan; <b>Reload</b> restores the saved catalog.</li>"
            "</ol>"
            "<h3>Process file uploads</h3>"
            "<ol>"
            "<li>Save the catalog first. Click <b>Load Settings / Review Queue</b> and set "
            "<b>Upload staging directory</b> to an existing writable directory on the server. Use a sibling "
            "of the published root, not a folder inside it or a parent of it. Click "
            "<b>Save Transfer Settings</b> and wait for confirmation.</li>"
            "<li>In <b>Client &gt; Files</b>, click <b>Upload File...</b>, choose a local file, and click "
            "<b>Upload</b>. It won't be downloadable until approved.</li>"
            "<li>Back in <b>Admin &gt; Files</b>, click <b>Load Settings / Review Queue</b> and select the "
            "upload. Use <b>Download for Review</b> to inspect it if needed.</li>"
            "<li>Choose an existing destination under the published root (<b>.</b> means the root) "
            "and click <b>Approve / Move to Directory</b>, or click <b>Delete Uploaded File</b> to reject "
            "and permanently delete it.</li>"
            "</ol>")
        layout.addWidget(instructions)
        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Close, dialog)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        dialog.resize(560, 440)
        dialog.open()

    def set_busy(self, busy):
        self.busy = busy
        for widget in (self.root_input, self.exclude_input,
                       self.import_button, self.save_button, self.table):
            widget.setEnabled(self.loaded and not busy)
        self.reload_button.setEnabled(not busy)
        self.update_entry_buttons()

    def update_entry_buttons(self):
        editable = self.loaded and not self.busy
        enabled = editable and self.controller.has_file_configuration
        self.new_entry_button.setEnabled(editable and (self.import_preview or enabled))
        self.delete_configuration_button.setEnabled(enabled and not self.import_preview)
        row = self.table.currentIndex().row()
        selected = editable and 0 <= row < self.entries_model.rowCount()
        persisted = selected and (self.entries_model.entries[row].get("id") or 0) > 0
        self.save_entry_button.setEnabled(enabled and persisted and not self.import_preview)
        self.delete_entry_button.setEnabled(selected and (self.import_preview or persisted))
        self.delete_entry_button.setText(
            "Remove Selected Entry" if self.import_preview else "Delete Selected Entry")
        self.compact_button.setEnabled(
            enabled and not self.import_preview and self.entries_model.missing_count > 0)

    def reload(self):
        if self.import_preview and self.loaded:
            answer = QtWidgets.QMessageBox.question(
                self, "Discard imported preview",
                "Discard the imported preview and its unsaved edits, and reload the server's saved catalog?",
                QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No, QtWidgets.QMessageBox.StandardButton.No)
            if answer != QtWidgets.QMessageBox.StandardButton.Yes:
                return
        self.loaded = False
        self.set_busy(True)
        self.status_label.setText("Loading file configuration...")
        self.request_timer.start()
        self.controller.get_file_configuration()

    def configuration_received(self, success, error, configuration):
        self.request_timer.stop()
        if success:
            self.loaded = True
            self.saved_configuration = configuration
            self.import_preview = False
            self.populate(configuration)
            count = self.entries_model.rowCount()
            missing = self.entries_model.missing_count
            status = "Loaded {} entries.".format(count)
            if missing:
                status += " {} missing from the server filesystem.".format(missing)
            if not count:
                status += " To populate the catalog, enter a server root and click Import / Replace Catalog."
            self.status_label.setText(status)
        else:
            self.status_label.setText("Could not load file configuration: " + error)
        self.set_busy(False)

    def request_timed_out(self):
        self.controller.cancel_file_request()
        scanning = self.scanning
        self.scanning = False
        self.loaded = False
        self.status_label.setText(
            "Server scan timed out; previous catalog retained. Reload before retrying."
            if scanning else
            "The server did not respond. Save status is unknown; reload before making further changes.")
        self.set_busy(False)

    def populate(self, configuration):
        self.root_input.setText(configuration["root"])
        self.exclude_input.setText(configuration["excludeRegex"])
        self.entries_model.replace_entries(configuration["entries"])

    def configuration(self):
        entries = []
        for source in self.entries_model.entries:
            entry = dict(source)
            entry.pop("exists", None)
            if entry["type"] == "file":
                entry["size"] = int(entry["size"])
            entries.append(entry)
        return validate_file_configuration({
            "id": 1 if self.controller.has_file_configuration else 0,
            "root": self.root_input.text(), "excludeRegex": self.exclude_input.text(), "entries": entries})

    def confirm_entry_reload(self, selected_row=None):
        try:
            current = self.configuration()
        except (ValueError, re.error) as error:
            self.status_label.setText("Cannot save: " + str(error))
            return False
        baseline = deepcopy(self.saved_configuration)
        if baseline is not None:
            for entry in baseline["entries"]:
                entry.pop("exists", None)
        if selected_row is not None and baseline is not None:
            baseline["entries"][selected_row] = current["entries"][selected_row]
        if current == baseline:
            return True
        return QtWidgets.QMessageBox.question(
            self, "Unsaved catalog changes",
            "This entry operation reloads the catalog and discards other unsaved changes. Continue?",
            QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No,
            QtWidgets.QMessageBox.StandardButton.No) == QtWidgets.QMessageBox.StandardButton.Yes

    def begin_entry_request(self):
        self.set_busy(True)
        self.status_label.setText("Saving file configuration...")
        self.request_timer.start()

    def new_entry(self):
        if not self.import_preview and not self.confirm_entry_reload():
            return
        dialog = FileEditDialog(self)
        if dialog.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            return
        entry = dialog.to_entry()
        if self.import_preview:
            if any(existing["path"] == entry["path"] for existing in self.entries_model.entries):
                self.status_label.setText("Cannot add entry: Path already exists: " + entry["path"])
                return
            self.entries_model.append_entry(entry)
            self.update_entry_buttons()
            return
        self.begin_entry_request()
        self.controller.create_file_entry(entry)

    def save_entry(self):
        row = self.table.currentIndex().row()
        if row < 0 or not self.confirm_entry_reload(row):
            return
        entry = self.configuration()["entries"][row]
        self.begin_entry_request()
        self.controller.update_file_entry(entry)

    def delete_entry(self):
        row = self.table.currentIndex().row()
        if row < 0:
            return
        if self.import_preview:
            self.entries_model.removeRow(row)
            self.update_entry_buttons()
            return
        entry_id = self.entries_model.entries[row]["id"]
        answer = QtWidgets.QMessageBox.question(
            self, "Delete file entry",
            "Delete this metadata entry? Files on disk are not deleted.\n"
            "The catalog will reload, discarding unsaved changes.",
            QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No, QtWidgets.QMessageBox.StandardButton.No)
        if answer != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        self.begin_entry_request()
        self.controller.delete_file_entry(entry_id)

    def delete_configuration(self):
        answer = QtWidgets.QMessageBox.question(
            self, "Delete file configuration",
            "Delete the root settings and all catalog metadata from the server?\n"
            "Files on disk are not deleted. Unsaved changes will be discarded.",
            QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No, QtWidgets.QMessageBox.StandardButton.No)
        if answer != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        self.begin_entry_request()
        self.controller.delete_file_configuration()

    def compact(self):
        if not self.compact_button.isEnabled() or not self.confirm_entry_reload():
            return
        missing = self.entries_model.missing_count
        answer = QtWidgets.QMessageBox.question(
            self, "Compact file catalog",
            "Remove all {} missing file and directory entries and their catalog data from the database?\n"
            "Files on disk are not deleted. Unsaved changes will be discarded.".format(missing),
            QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No, QtWidgets.QMessageBox.StandardButton.No)
        if answer != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        self.begin_entry_request()
        self.status_label.setText("Compacting missing file and directory entries...")
        self.controller.compact_file_entries()

    def compaction_completed(self, success, error, removed_count):
        if not success:
            self.request_timer.stop()
            self.status_label.setText("Compaction failed: " + error)
            self.set_busy(False)
            return
        self.status_label.setText(
            "Compacted {} missing entries. Reloading file configuration...".format(removed_count))
        self.loaded = False
        self.request_timer.start()
        self.controller.get_file_configuration()

    def import_catalog(self):
        if not self.root_input.text().strip():
            self.status_label.setText("Cannot import: Enter a server root directory before importing.")
            return
        if self.entries_model.rowCount():
            answer = QtWidgets.QMessageBox.question(
                self, "Replace file catalog",
                "Replace the displayed catalog and unsaved edits with a new scan?\n"
                "The server's saved catalog is unchanged until you submit.",
                QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No, QtWidgets.QMessageBox.StandardButton.No)
            if answer != QtWidgets.QMessageBox.StandardButton.Yes:
                return
        self.set_busy(True)
        self.scanning = True
        self.status_label.setText("Scanning server filesystem...")
        self.request_timer.start()
        self.controller.scan_file_directory(self.root_input.text(), self.exclude_input.text())

    @QtCore.pyqtSlot(bool, str, object)
    def import_completed(self, success, error, configuration):
        self.request_timer.stop()
        self.scanning = False
        if not success:
            self.status_label.setText("Import failed; previous catalog retained: " + error)
            self.set_busy(False)
            return
        self.populate(configuration)
        self.import_preview = True
        self.loaded = True
        status = "Imported {} entries for review. ".format(self.entries_model.rowCount())
        if not any(entry["type"] == "file" for entry in configuration["entries"]):
            status += (
                "No downloadable files found. Check the server root and try importing with a blank exclude regex. ")
        status += "Review the entries, then click Submit / Save Changes to publish. Nothing has been saved."
        self.status_label.setText(status)
        self.set_busy(False)

    def save_changes(self):
        if not self.import_preview and not self.entries_model.rowCount() and self.root_input.text().strip():
            self.status_label.setText(
                "Cannot save: No catalog entries to publish. Click Import / Replace Catalog to scan the server first.")
            return
        try:
            configuration = self.configuration()
        except (ValueError, re.error) as error:
            self.status_label.setText("Cannot save: " + str(error))
            self.set_busy(False)
            return
        self.set_busy(True)
        self.status_label.setText("Saving file configuration...")
        self.request_timer.start()
        self.controller.save_file_configuration(configuration)

    def save_completed(self, success, error):
        self.request_timer.stop()
        if success:
            self.loaded = False
            self.status_label.setText("Saved. Reloading file configuration...")
            self.request_timer.start()
        else:
            self.status_label.setText("Save failed; changes are not saved: " + error)
            self.set_busy(False)
