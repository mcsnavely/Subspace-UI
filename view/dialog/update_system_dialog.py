# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtCore, QtWidgets
from PyQt6.QtCore import pyqtSignal, pyqtSlot
from PyQt6.QtWidgets import QFormLayout, QLabel, QWidget, QVBoxLayout, QLineEdit
from utils.remote_endpoint import parse_remote_endpoint
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout
from view.custom_ui_components.custom_ui_controls.password_line_edit import PasswordLineEdit


class UpdateSystemDialog(QWidget):
    update_system_ok = pyqtSignal()
    update_system_cancel = pyqtSignal()

    def __init__(self, system_to_update):
        super().__init__()
        self.__system_to_update = system_to_update

        self.setWindowModality(QtCore.Qt.WindowModality.ApplicationModal)
        self.setWindowTitle("Update Remote System")
        self.setMinimumSize(400, 160)
        self.setMaximumWidth(560)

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

        ip_input = QLineEdit()
        self.ip_input = ip_input
        ip_input.setPlaceholderText("server.example.com:1776")
        ip_input.setMaxLength(1024)
        ip_input.setMinimumSize(280, 20)
        ip_input.setMaximumSize(480, 20)

        user_id_input = QLineEdit()
        self.user_id_input = user_id_input
        user_id_input.setMaxLength(1024)
        user_id_input.setMinimumSize(280, 20)
        user_id_input.setMaximumSize(480, 20)

        user_name_input = QLineEdit()
        self.user_name_input = user_name_input
        user_name_input.setPlaceholderText("first last")
        user_name_input.setMaxLength(1024)
        user_name_input.setMinimumSize(280, 20)
        user_name_input.setMaximumSize(480, 20)

        password_input = PasswordLineEdit()
        self.password_input = password_input
        password_input.setMaxLength(1024)
        password_input.setMinimumSize(280, 20)
        password_input.setMaximumSize(480, 20)

        flo.addRow("Name", name_input)
        flo.addRow("Host or IP:Port", ip_input)
        flo.addRow("User Id", user_id_input)
        flo.addRow("User Name", user_name_input)
        flo.addRow("Password", password_input)
        self.address_error = QLabel()
        self.address_error.setWordWrap(True)
        self.address_error.hide()
        flo.addRow(self.address_error)
        ip_input.textChanged.connect(self.address_error.hide)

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
        self.name_input.setText(self.__system_to_update.systemName)
        self.ip_input.setText(self.__system_to_update.ipAddress)
        self.user_id_input.setText(self.__system_to_update.userId)
        self.user_name_input.setText(self.__system_to_update.userName)
        self.password_input.setText(self.__system_to_update.password)
        super().show()

    @pyqtSlot()
    def ok_pressed(self):
        changed = False
        if self.password_input.text() != self.__system_to_update.password or \
                self.user_name_input.text() != self.__system_to_update.userName or \
                self.user_id_input.text() != self.__system_to_update.userId or \
                self.ip_input.text() != self.__system_to_update.ipAddress or \
                self.name_input.text() != self.__system_to_update.systemName:
            changed = True

        if not changed:
            return
        try:
            parse_remote_endpoint(self.ip_input.text())
        except ValueError as error:
            self.address_error.setText(str(error))
            self.address_error.show()
            self.ip_input.setFocus()
            return
        if self.name_input.text():
            self.ip_input.setText(self.ip_input.text().strip())
            self.update_system_ok.emit()
            self.hide()

    @pyqtSlot()
    def cancel_pressed(self):
        self.name_input.clear()
        self.user_id_input.clear()
        self.ip_input.clear()
        self.user_name_input.clear()
        self.password_input.clear()
        self.update_system_cancel.emit()
        self.hide()
