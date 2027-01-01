# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import logging

from PyQt6 import QtCore, QtGui, QtWidgets
from utils.avatar import avatar_pixmap
from utils.color_scheme import status_color

from view.custom_ui_components.remote_client.views.base_view import BaseView


USER_ID_ROLE = QtCore.Qt.ItemDataRole.UserRole
ONLINE_ROLE = QtCore.Qt.ItemDataRole.UserRole + 1
SUPER_ADMIN_ROLE = QtCore.Qt.ItemDataRole.UserRole + 2
AVATAR_SIZE = 24
logger = logging.getLogger(__name__)


class ForceOfflineDialog(QtWidgets.QDialog):
    def __init__(self, usernames, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Force Users Offline")
        layout = QtWidgets.QVBoxLayout(self)
        prompt = QtWidgets.QLabel(
            "Disconnect the following user(s) immediately?" if len(usernames) > 1
            else "Disconnect the following user immediately?", self)
        layout.addWidget(prompt)
        self.users_list = QtWidgets.QListWidget(self)
        self.users_list.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.NoSelection)
        self.users_list.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)
        for username in usernames:
            item = QtWidgets.QListWidgetItem(username)
            item.setFlags(QtCore.Qt.ItemFlag.ItemIsEnabled)
            self.users_list.addItem(item)
        layout.addWidget(self.users_list)
        self.ban_checkbox = QtWidgets.QCheckBox("Also ban these users from logging on again", self)
        layout.addWidget(self.ban_checkbox)
        self.button_box = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok | QtWidgets.QDialogButtonBox.StandardButton.Cancel, self)
        self.button_box.button(QtWidgets.QDialogButtonBox.StandardButton.Ok).setText("Force Offline")
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        layout.addWidget(self.button_box)

    def ban_selected(self) -> bool:
        return self.ban_checkbox.isChecked()


class UserListView(BaseView):
    REFRESH_INTERVAL_MS = 2000
    REQUEST_TIMEOUT_MS = 15000

    def __init__(self, session_id, client_controller):
        super().__init__(session_id, client_controller)
        self.setObjectName("user_list_tab")
        layout = QtWidgets.QVBoxLayout(self)
        self.status_label = QtWidgets.QLabel("Open List All Users to load users", self)
        self.status_label.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        layout.addWidget(self.status_label)
        self.users_table = QtWidgets.QTableWidget(0, 3, self)
        self.users_table.setHorizontalHeaderLabels(["Username", "Last connection", "Last IP"])
        self.users_table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.users_table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.users_table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.ExtendedSelection)
        self.users_table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.Stretch)
        self.users_table.verticalHeader().hide()
        self.users_table.setIconSize(QtCore.QSize(AVATAR_SIZE, AVATAR_SIZE))
        layout.addWidget(self.users_table)
        button_layout = QtWidgets.QHBoxLayout()
        button_layout.addStretch()
        self.force_offline_button = QtWidgets.QPushButton("Force Offline...", self)
        self.force_offline_button.setToolTip(
            "Super admins only: disconnect selected online users, excluding yourself and super admins")
        self.force_offline_button.setEnabled(False)
        self.force_offline_button.clicked.connect(self.force_selected_offline)
        button_layout.addWidget(self.force_offline_button)
        layout.addLayout(button_layout)
        self._pending_result_message = None
        self._request_pending = False
        self._refresh_queued = False
        self._refresh_timer = QtCore.QTimer(self)
        self._refresh_timer.setInterval(self.REFRESH_INTERVAL_MS)
        self._refresh_timer.timeout.connect(self.request_users)
        self._request_timeout = QtCore.QTimer(self)
        self._request_timeout.setSingleShot(True)
        self._request_timeout.setInterval(self.REQUEST_TIMEOUT_MS)
        self._request_timeout.timeout.connect(self.request_timed_out)
        self.users_table.itemSelectionChanged.connect(self.update_force_offline_button)
        client_controller.register_user_list_session(self.session)
        client_controller.user_list_received.connect(self.show_users)
        client_controller.user_list_failed.connect(self.show_error)
        client_controller.user_status_changed.connect(self.refresh_if_visible, QtCore.Qt.ConnectionType.QueuedConnection)
        client_controller.users_disconnected.connect(self.show_disconnect_result)
        client_controller.users_disconnect_failed.connect(self.show_disconnect_error)
        client_controller.avatars_model.avatars_changed.connect(self.show_avatars)

    def showEvent(self, event):
        super().showEvent(event)
        self._refresh_timer.start()

    def hideEvent(self, event):
        self._refresh_timer.stop()
        self._refresh_queued = False
        super().hideEvent(event)

    def refresh(self):
        self._pending_result_message = None
        self.users_table.setRowCount(0)
        self.status_label.setText("Loading users...")
        self.request_users()

    @QtCore.pyqtSlot(str)
    def refresh_if_visible(self, session_id):
        if session_id == self._session_id and self.isVisible():
            self.request_users()

    def request_users(self):
        if self._request_pending:
            self._refresh_queued = True
            return
        self._request_pending = True
        self._request_timeout.start()
        try:
            self._client_controller.get_all_users_with_status(self._session_id)
        except (OSError, RuntimeError, ValueError) as error:
            logger.warning("Unable to request user list for session %s: %s", self._session_id, error)
            self.show_error(self._session_id, str(error))

    def request_timed_out(self):
        logger.warning("User list request timed out for session %s", self._session_id)
        self._refresh_queued = False
        self.show_error(self._session_id, "Request timed out")

    def finish_request(self):
        self._request_pending = False
        self._request_timeout.stop()
        queued = self._refresh_queued
        self._refresh_queued = False
        if queued and self.isVisible():
            self.request_users()

    @QtCore.pyqtSlot(str, list)
    def show_users(self, session_id, users):
        if session_id != self._session_id:
            return
        selected_ids = {
            self.users_table.item(index.row(), 0).data(USER_ID_ROLE)
            for index in self.users_table.selectionModel().selectedRows()
            if self.users_table.item(index.row(), 0) is not None
        }
        selected_ids.discard(None)
        self.users_table.setUpdatesEnabled(False)
        blocker = QtCore.QSignalBlocker(self.users_table.selectionModel())
        self.users_table.clearSelection()
        self.users_table.setRowCount(len(users))
        for row, user in enumerate(users):
            username = QtWidgets.QTableWidgetItem(user["username"])
            online = user["status"] == "ONLINE"
            username.setData(USER_ID_ROLE, user.get("id"))
            username.setData(ONLINE_ROLE, online)
            username.setData(SUPER_ADMIN_ROLE, user.get("superAdmin", False))
            username.setToolTip("Online" if online else "Offline")
            if online:
                font = username.font()
                font.setBold(True)
                username.setFont(font)
                username.setForeground(status_color("attention"))
            self.users_table.setItem(row, 0, username)
            self.users_table.setItem(
                row, 1, QtWidgets.QTableWidgetItem(user.get("lastConnectionDate") or "Never"))
            self.users_table.setItem(
                row, 2, QtWidgets.QTableWidgetItem(user.get("lastIpAddress") or "Unknown"))
            if user.get("id") in selected_ids:
                self.users_table.selectionModel().select(
                    self.users_table.model().index(row, 0),
                    QtCore.QItemSelectionModel.SelectionFlag.Select | QtCore.QItemSelectionModel.SelectionFlag.Rows)
        del blocker
        self.users_table.setUpdatesEnabled(True)
        status = "{0} users".format(len(users)) if users else "No users found"
        if self._pending_result_message:
            status = "{0} - {1}".format(self._pending_result_message, status)
        self.status_label.setText(status)
        self.update_force_offline_button()
        self.show_avatars(session_id)
        self.__request_avatars(users)
        self.finish_request()

    def __request_avatars(self, users):
        user_ids = [user["id"] for user in users if user.get("id") is not None]
        if not user_ids:
            return
        try:
            self._client_controller.request_user_avatars(self._session_id, user_ids)
        except (OSError, RuntimeError, ValueError) as error:
            logger.warning("Unable to request avatars for session %s: %s", self._session_id, error)

    @QtCore.pyqtSlot(str)
    def show_avatars(self, session_id):
        if session_id != self._session_id:
            return
        model = self._client_controller.avatars_model
        for row in range(self.users_table.rowCount()):
            item = self.users_table.item(row, 0)
            if item is not None:
                item.setIcon(QtGui.QIcon(avatar_pixmap(
                    model.get(session_id, item.data(USER_ID_ROLE)), item.text(), AVATAR_SIZE)))

    @QtCore.pyqtSlot(str, str)
    def show_error(self, session_id, message):
        if session_id != self._session_id:
            return
        self.users_table.setRowCount(0)
        self.status_label.setText("Unable to load users: {0}".format(message))
        self.update_force_offline_button()
        self.finish_request()

    def selected_online_users(self):
        users = []
        rows = sorted({index.row() for index in self.users_table.selectionModel().selectedRows()})
        for row in rows:
            item = self.users_table.item(row, 0)
            if item is None:
                continue
            user_id = item.data(USER_ID_ROLE)
            if user_id is None:
                continue
            if item.data(SUPER_ADMIN_ROLE) or str(user_id) == str(self.session.user_id):
                return []
            if not item.data(ONLINE_ROLE):
                continue
            users.append((int(user_id), item.text()))
        return users

    def update_force_offline_button(self):
        self.force_offline_button.setEnabled(bool(self.selected_online_users()))

    def force_selected_offline(self):
        users = self.selected_online_users()
        if not users:
            return
        dialog = ForceOfflineDialog([username for _, username in users], self)
        if dialog.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            return
        self._pending_result_message = None
        try:
            self._client_controller.force_users_offline(
                self._session_id, [user_id for user_id, _ in users], dialog.ban_selected())
        except (OSError, RuntimeError, ValueError) as error:
            self.show_disconnect_error(self._session_id, str(error))
            return
        self.status_label.setText("Forcing {0} user(s) offline...".format(len(users)))

    @QtCore.pyqtSlot(str, dict)
    def show_disconnect_result(self, session_id, result):
        if session_id != self._session_id:
            return
        message = "Forced {0} user(s) offline".format(len(result.get("disconnected", [])))
        if result.get("banned"):
            message += ", banned {0}".format(len(result["banned"]))
        if result.get("notFound"):
            message += ", {0} not found".format(len(result["notFound"]))
        self._pending_result_message = message
        self.status_label.setText(message)

    @QtCore.pyqtSlot(str, str)
    def show_disconnect_error(self, session_id, message):
        if session_id != self._session_id:
            return
        self.status_label.setText("Unable to force users offline: {0}".format(message))
