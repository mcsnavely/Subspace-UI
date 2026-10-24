from PyQt5 import QtCore, QtWidgets
from utils.color_scheme import status_color

from view.custom_ui_components.remote_client.views.base_view import BaseView


class UserListView(BaseView):
    def __init__(self, session_id, client_controller):
        super().__init__(session_id, client_controller)
        self.setObjectName("user_list_tab")
        layout = QtWidgets.QVBoxLayout(self)
        self.status_label = QtWidgets.QLabel("Open List All Users to load users", self)
        self.status_label.setTextFormat(QtCore.Qt.PlainText)
        layout.addWidget(self.status_label)
        self.users_table = QtWidgets.QTableWidget(0, 3, self)
        self.users_table.setHorizontalHeaderLabels(["Username", "Last connection", "Last IP"])
        self.users_table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.users_table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.users_table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        self.users_table.verticalHeader().hide()
        layout.addWidget(self.users_table)
        client_controller.register_user_list_session(self.session)
        client_controller.user_list_received.connect(self.show_users)
        client_controller.user_list_failed.connect(self.show_error)

    def refresh(self):
        self.users_table.setRowCount(0)
        self.status_label.setText("Loading users...")
        try:
            self._client_controller.get_all_users_with_status(self._session_id)
        except (OSError, RuntimeError, ValueError) as error:
            self.show_error(self._session_id, str(error))

    @QtCore.pyqtSlot(str, list)
    def show_users(self, session_id, users):
        if session_id != self._session_id:
            return
        self.users_table.setRowCount(len(users))
        for row, user in enumerate(users):
            username = QtWidgets.QTableWidgetItem(user["username"])
            online = user["status"] == "ONLINE"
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
        self.status_label.setText("{0} users".format(len(users)) if users else "No users found")

    @QtCore.pyqtSlot(str, str)
    def show_error(self, session_id, message):
        if session_id != self._session_id:
            return
        self.users_table.setRowCount(0)
        self.status_label.setText("Unable to load users: {0}".format(message))
