# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtCore, QtWidgets
from PyQt6.QtCore import pyqtSignal, pyqtSlot
from PyQt6.QtWidgets import QFormLayout, QLineEdit, QVBoxLayout, QWidget
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout


class AddTopicDialog(QWidget):
    add_topic_ok = pyqtSignal()
    add_topic_cancel = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setWindowModality(QtCore.Qt.WindowModality.ApplicationModal)
        self.setWindowTitle("Add New Topic")
        self.setMinimumSize(400, 120)
        self.setMaximumSize(480, 160)

        layout = QVBoxLayout()
        form_layout = QFormLayout()
        button_layout = ButtonFlowLayout()
        layout.addLayout(form_layout)
        layout.addLayout(button_layout)

        self.name_input = QLineEdit()
        self.name_input.setMaxLength(128)
        self.name_input.returnPressed.connect(self.enter_pressed)
        form_layout.addRow("Name", self.name_input)

        self.ok_button = QtWidgets.QPushButton("OK")
        self.ok_button.clicked.connect(self.ok_pressed)
        button_layout.addWidget(self.ok_button)

        self.cancel_button = QtWidgets.QPushButton("Cancel")
        self.cancel_button.clicked.connect(self.cancel_pressed)
        button_layout.addWidget(self.cancel_button)
        self.setLayout(layout)

    def show(self) -> None:
        self.name_input.clear()
        super().show()

    @pyqtSlot()
    def enter_pressed(self):
        if self.name_input.text().strip():
            self.ok_pressed()
        else:
            self.cancel_pressed()

    @pyqtSlot()
    def ok_pressed(self):
        if self.name_input.text().strip():
            self.add_topic_ok.emit()
            self.hide()

    @pyqtSlot()
    def cancel_pressed(self):
        self.name_input.clear()
        self.add_topic_cancel.emit()
        self.hide()