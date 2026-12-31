# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from uuid import uuid4

from PyQt6 import QtCore, QtWidgets
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout


class SendNotificationDialog(QtWidgets.QDialog):
    def __init__(self, session_id, controller, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Send Notification")
        self.setObjectName("send_notification_dialog")
        self.resize(460, 520)
        self.__session_id = session_id
        self.__controller = controller
        self.__request_id = None
        self.__sending = False
        layout = QtWidgets.QVBoxLayout(self)
        layout.addWidget(QtWidgets.QLabel("Recipients (including offline users)", self))
        self.search = QtWidgets.QLineEdit(self)
        self.search.setPlaceholderText("Filter users...")
        layout.addWidget(self.search)
        self.recipients = QtWidgets.QListWidget(self)
        self.recipients.setMinimumHeight(90)
        layout.addWidget(self.recipients, 1)
        self.search.textChanged.connect(self.filter_recipients)
        self.subject = QtWidgets.QLineEdit(self)
        self.subject.setAccessibleName("Notification subject")
        self.message = QtWidgets.QPlainTextEdit(self)
        self.message.setAccessibleName("Notification message")
        layout.addWidget(QtWidgets.QLabel("Subject", self))
        layout.addWidget(self.subject)
        layout.addWidget(QtWidgets.QLabel("Message", self))
        layout.addWidget(self.message, 1)
        self.status = QtWidgets.QLabel("Loading users...", self)
        self.status.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        buttons = ButtonFlowLayout()
        self.send_button = QtWidgets.QPushButton("Send", self)
        self.reload_button = QtWidgets.QPushButton("Reload Users", self)
        self.cancel_button = QtWidgets.QPushButton("Cancel", self)
        for button in (self.send_button, self.reload_button, self.cancel_button):
            buttons.addWidget(button)
        layout.addLayout(buttons)
        self.cancel_button.clicked.connect(self.reject)
        self.send_button.clicked.connect(self.send_notification)
        self.reload_button.clicked.connect(self.load_recipients)
        controller.compose_completed.connect(self.request_completed)
        self.__timer = QtCore.QTimer(self)
        self.__timer.setSingleShot(True)
        self.__timer.setInterval(15000)
        self.__timer.timeout.connect(self.timed_out)
        QtCore.QTimer.singleShot(0, self.load_recipients)

    def filter_recipients(self, text):
        for row in range(self.recipients.count()):
            item = self.recipients.item(row)
            item.setHidden(text.casefold() not in item.text().casefold())

    def set_pending(self, sending):
        self.__sending = sending
        pending = self.__request_id is not None
        self.send_button.setEnabled(not pending)
        self.reload_button.setEnabled(not pending)
        for field in (self.recipients, self.subject, self.message):
            field.setEnabled(not sending)

    def load_recipients(self):
        if self.__request_id is not None:
            return
        self.__request_id = str(uuid4())
        self.set_pending(False)
        self.status.setText("Loading users...")
        self.__timer.start()
        try:
            self.__controller.request_recipients(self.__session_id, self.__request_id)
        except (OSError, RuntimeError, ValueError) as error:
            self.request_completed(self.__session_id, self.__request_id, "ERROR", None, str(error))

    def send_notification(self):
        recipients = [self.recipients.item(row).data(QtCore.Qt.ItemDataRole.UserRole)
                      for row in range(self.recipients.count())
                      if self.recipients.item(row).checkState() == QtCore.Qt.CheckState.Checked]
        if not recipients or not self.subject.text().strip() or not self.message.toPlainText().strip():
            self.status.setText("Choose at least one recipient and enter a subject and message.")
            return
        self.__request_id = str(uuid4())
        self.set_pending(True)
        self.status.setText("Sending...")
        self.__timer.start()
        try:
            self.__controller.send_notification(
                self.__session_id, self.__request_id, recipients, self.subject.text(), self.message.toPlainText())
        except (OSError, RuntimeError, ValueError) as error:
            self.request_completed(self.__session_id, self.__request_id, "ERROR", None, str(error))

    @QtCore.pyqtSlot(str, str, str, object, str)
    def request_completed(self, session_id, request_id, code, payload, error):
        if session_id != self.__session_id or request_id != self.__request_id:
            return
        sending = self.__sending
        self.__request_id = None
        self.__timer.stop()
        self.set_pending(False)
        if code != "OK":
            self.status.setText(("Unable to send: " if sending else "Unable to load users: ") + error)
            return
        if sending:
            self.subject.clear()
            self.message.clear()
            self.search.clear()
            for row in range(self.recipients.count()):
                self.recipients.item(row).setCheckState(QtCore.Qt.CheckState.Unchecked)
            self.status.setText("Notification sent. Offline recipients will receive it when they log in.")
            self.accept()
        else:
            checked = {self.recipients.item(row).data(QtCore.Qt.ItemDataRole.UserRole)
                       for row in range(self.recipients.count())
                       if self.recipients.item(row).checkState() == QtCore.Qt.CheckState.Checked}
            self.recipients.clear()
            for user in payload:
                item = QtWidgets.QListWidgetItem(
                    "{} (#{}; {})".format(user["username"], user["id"], user["status"].lower()),
                    self.recipients)
                item.setData(QtCore.Qt.ItemDataRole.UserRole, user["id"])
                item.setFlags(item.flags() | QtCore.Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(QtCore.Qt.CheckState.Checked if user["id"] in checked else QtCore.Qt.CheckState.Unchecked)
            self.filter_recipients(self.search.text())
            self.status.setText("Select one or more recipients.")

    def timed_out(self):
        self.__controller.cancel_compose_request(self.__request_id)
        error = ("No server confirmation received. Delivery is unknown; check before resending."
                 if self.__sending else "Timed out loading recipients. Use Reload Users to retry.")
        self.request_completed(self.__session_id, self.__request_id, "TIMEOUT", None, error)

    def reject(self):
        if self.__sending:
            self.status.setText("Waiting for server confirmation before closing.")
            return
        if self.__request_id is not None:
            self.__controller.cancel_compose_request(self.__request_id)
            self.__request_id = None
        self.__timer.stop()
        super().reject()
