# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtWidgets

from utils.file_catalog import validate_file_configuration
from utils.byte_size import format_byte_size


class FileEditDialog(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("New File Entry")
        layout = QtWidgets.QVBoxLayout(self)
        form = QtWidgets.QFormLayout()
        self.path_input = QtWidgets.QLineEdit(self)
        self.type_input = QtWidgets.QComboBox(self)
        self.type_input.addItems(["file", "directory"])
        self.size_input = QtWidgets.QLineEdit("0", self)
        self.description_input = QtWidgets.QPlainTextEdit(self)
        form.addRow("Relative path / filename:", self.path_input)
        form.addRow("Type:", self.type_input)
        form.addRow("Size (bytes):", self.size_input)
        self.size_label = QtWidgets.QLabel(self)
        form.addRow("File size:", self.size_label)
        form.addRow("Description:", self.description_input)
        layout.addLayout(form)
        self.type_input.currentTextChanged.connect(
            lambda kind: self.size_input.setEnabled(kind == "file"))
        self.size_input.textChanged.connect(self.update_size_label)
        self.type_input.currentTextChanged.connect(self.update_size_label)
        self.update_size_label()
        self.error_label = QtWidgets.QLabel(self)
        self.error_label.setWordWrap(True)
        layout.addWidget(self.error_label)
        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Save | QtWidgets.QDialogButtonBox.StandardButton.Cancel, parent=self)
        buttons.accepted.connect(self.validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.resize(450, 280)

    def to_entry(self):
        kind = self.type_input.currentText()
        entry = {"id": 0, "path": self.path_input.text(), "type": kind,
                 "size": int(self.size_input.text()) if kind == "file" else None,
                 "description": self.description_input.toPlainText()}
        validate_file_configuration({"root": "", "excludeRegex": "", "entries": [entry]})
        return entry

    def update_size_label(self):
        if self.type_input.currentText() == "directory":
            self.size_label.clear()
            return
        try:
            size = int(self.size_input.text())
        except ValueError:
            self.size_label.setText("Invalid byte count")
            return
        self.size_label.setText(format_byte_size(size) or "Invalid byte count")

    def validate_and_accept(self):
        try:
            self.to_entry()
        except ValueError as error:
            self.error_label.setText(str(error))
            return
        self.accept()
