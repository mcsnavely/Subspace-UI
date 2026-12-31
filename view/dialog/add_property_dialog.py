# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtWidgets, QtCore
from PyQt6.QtCore import pyqtSlot, pyqtSignal
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLineEdit, QFormLayout
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout


class AddPropertyDialog(QWidget):
    add_property_ok = pyqtSignal()
    add_property_cancel = pyqtSignal()

    def __init__(self):
        super().__init__()

        self.setWindowModality(QtCore.Qt.WindowModality.ApplicationModal)
        self.setWindowTitle("Add New Property")
        self.setMinimumSize(400, 120)
        self.setMaximumSize(480, 160)

        vertical_layout_widget = QVBoxLayout()
        flo = QFormLayout()
        button_layout = ButtonFlowLayout()

        vertical_layout_widget.addLayout(flo)
        vertical_layout_widget.addLayout(button_layout)

        name_input = QLineEdit()
        self.name_input = name_input
        name_input.setMaxLength(128)
        name_input.setMinimumSize(280, 20)
        name_input.setMaximumSize(480, 20)

        value_input = QLineEdit()
        self.value_input = value_input
        value_input.setMaxLength(1024)
        value_input.setMinimumSize(280, 20)
        value_input.setMaximumSize(480, 20)

        flo.addRow("Name", name_input)
        flo.addRow("Value", value_input)

        ok_button = QtWidgets.QPushButton()
        self.ok_button = ok_button
        ok_button.setObjectName("ok_button")
        ok_button.setText("OK")
        ok_button.clicked.connect(self.ok_pressed)
        button_layout.addWidget(ok_button)

        cancel_button = QtWidgets.QPushButton()
        self.cancel_button = cancel_button
        cancel_button.setObjectName("reset_button")
        cancel_button.setText("Cancel")
        cancel_button.clicked.connect(self.cancel_pressed)
        button_layout.addWidget(cancel_button)

        self.setLayout(vertical_layout_widget)

    def show(self) -> None:
        self.name_input.setText("")
        self.value_input.setText("")
        super().show()

    @pyqtSlot()
    def ok_pressed(self):
        if len(self.value_input.text()) > 0 and len(self.name_input.text()) > 0:
            self.add_property_ok.emit()
            self.hide()

    @pyqtSlot()
    def cancel_pressed(self):
        self.name_input.clear()
        self.value_input.clear()
        self.add_property_cancel.emit()
        self.hide()
