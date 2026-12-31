# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtCore, QtWidgets
from PyQt6.QtCore import pyqtSignal, pyqtSlot
from PyQt6.QtWidgets import (QCheckBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                              QPushButton, QTextEdit, QVBoxLayout, QWidget)
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout


class NewMessageDialog(QWidget):
    new_message_ok = pyqtSignal()
    new_message_cancel = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setWindowModality(QtCore.Qt.WindowModality.ApplicationModal)
        self.setWindowTitle("New Message")
        self.setMinimumSize(760, 420)
        self.setMaximumSize(960, 600)
        self.__default_recipient_id = None
        self.__pending_recipient_ids = set()
        self.__users_loaded = False
        self.__updating_selection_controls = False

        layout = QVBoxLayout()
        content_layout = QHBoxLayout()
        layout.addLayout(content_layout)

        message_layout = QVBoxLayout()
        content_layout.addLayout(message_layout, 2)

        message_layout.addWidget(QLabel("Title"))
        self.title_input = QLineEdit()
        self.title_input.setMaxLength(256)
        message_layout.addWidget(self.title_input)

        message_layout.addWidget(QLabel("Body"))
        self.body_input = QTextEdit()
        self.body_input.setMinimumHeight(180)
        message_layout.addWidget(self.body_input)

        self.private_checkbox = QCheckBox("Private")
        self.private_checkbox.setToolTip("Mark this message as private")
        message_layout.addWidget(self.private_checkbox)

        recipients_layout = QVBoxLayout()
        content_layout.addLayout(recipients_layout, 1)

        recipients_layout.addWidget(QLabel("Recipients"))
        self.recipients_status_label = QLabel("Loading recipients...")
        recipients_layout.addWidget(self.recipients_status_label)

        self.recipients_list = QListWidget()
        self.recipients_list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.recipients_list.itemSelectionChanged.connect(self.__sync_selection_controls)
        recipients_layout.addWidget(self.recipients_list)

        recipient_button_layout = QHBoxLayout()
        self.select_all_control = QCheckBox("Select All")
        self.select_all_control.clicked.connect(self.select_all_recipients)
        recipient_button_layout.addWidget(self.select_all_control)
        self.deselect_all_control = QCheckBox("Deselect All")
        self.deselect_all_control.clicked.connect(self.deselect_all_recipients)
        recipient_button_layout.addWidget(self.deselect_all_control)
        recipients_layout.addLayout(recipient_button_layout)

        button_layout = ButtonFlowLayout()
        layout.addLayout(button_layout)

        self.save_button = QtWidgets.QPushButton("Save")
        self.save_button.clicked.connect(self.save_pressed)
        button_layout.addWidget(self.save_button)

        self.cancel_button = QtWidgets.QPushButton("Cancel")
        self.cancel_button.clicked.connect(self.cancel_pressed)
        button_layout.addWidget(self.cancel_button)

        self.setLayout(layout)

    def show(self) -> None:
        self.open_for_new(None)

    def open_for_new(self, default_recipient_id) -> None:
        self.setWindowTitle("New Message")
        self.title_input.clear()
        self.body_input.clear()
        self.private_checkbox.setChecked(False)
        self.__prepare_recipients(default_recipient_id, [])
        super().show()

    def open_for_edit(self, title: str, body: str, recipient_ids=None, default_recipient_id=None,
                      is_private: bool = False) -> None:
        self.setWindowTitle("Edit Message")
        self.title_input.setText(title)
        self.body_input.setPlainText(body)
        self.private_checkbox.setChecked(bool(is_private))
        self.__prepare_recipients(default_recipient_id, recipient_ids or [])
        super().show()

    def is_private(self) -> bool:
        return self.private_checkbox.isChecked()

    def open_for_reply(self, title: str, body: str, author_user_id, is_private: bool = False) -> None:
        self.setWindowTitle("New Message")
        self.title_input.setText("RE: " + title)
        self.body_input.setPlainText(body)
        self.private_checkbox.setChecked(bool(is_private))
        self.__prepare_recipients(None, [author_user_id])
        super().show()

    def recipients(self) -> list:
        recipient_ids = set()
        if not self.__users_loaded:
            recipient_ids.update(self.__pending_recipient_ids)
        if self.__default_recipient_id:
            recipient_ids.add(self.__default_recipient_id)
        recipient_ids.update(
            str(item.data(QtCore.Qt.ItemDataRole.UserRole)) for item in self.recipients_list.selectedItems())
        return sorted(recipient_ids, key=lambda recipient_id: int(recipient_id))

    def set_users(self, users) -> None:
        self.__users_loaded = True
        self.recipients_list.clear()
        for user in users:
            user_id = str(user.get("id", ""))
            if not user_id or user_id == self.__default_recipient_id:
                continue
            item = QListWidgetItem(str(user.get("username", "")))
            item.setData(QtCore.Qt.ItemDataRole.UserRole, user_id)
            self.recipients_list.addItem(item)
            item.setSelected(user_id in self.__pending_recipient_ids)

        self.recipients_status_label.setText(
            "" if self.recipients_list.count() else "No other users available")
        self.__sync_selection_controls()

    @pyqtSlot()
    def select_all_recipients(self):
        if self.__updating_selection_controls:
            return
        self.recipients_list.selectAll()

    @pyqtSlot()
    def deselect_all_recipients(self):
        if self.__updating_selection_controls:
            return
        self.recipients_list.clearSelection()

    def __prepare_recipients(self, default_recipient_id, recipient_ids):
        self.__users_loaded = False
        self.__default_recipient_id = str(default_recipient_id) if default_recipient_id else None
        self.__pending_recipient_ids = {str(recipient_id) for recipient_id in recipient_ids}
        if self.__default_recipient_id:
            self.__pending_recipient_ids.add(self.__default_recipient_id)
        self.recipients_list.clear()
        self.recipients_status_label.setText("Loading recipients...")
        self.__sync_selection_controls()

    @pyqtSlot()
    def __sync_selection_controls(self):
        selected_count = len(self.recipients_list.selectedItems())
        total_count = self.recipients_list.count()
        self.__updating_selection_controls = True
        self.select_all_control.setChecked(total_count > 0 and selected_count == total_count)
        self.deselect_all_control.setChecked(selected_count == 0)
        self.__updating_selection_controls = False

    @pyqtSlot()
    def save_pressed(self):
        if self.title_input.text().strip() and self.body_input.toPlainText().strip():
            self.new_message_ok.emit()

    def save_succeeded(self):
        self.hide()

    @pyqtSlot()
    def cancel_pressed(self):
        self.new_message_cancel.emit()
        self.hide()
