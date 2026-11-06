import json

from PyQt5 import QtWidgets
from PyQt5.QtCore import pyqtSignal, pyqtSlot, Qt
from PyQt5.QtWidgets import QHBoxLayout, QWidget, QLabel, QVBoxLayout, QListWidgetItem, \
    QListWidget, QPlainTextEdit, QPushButton

from controller.services.session.session_factory import SessionFactory
from view.dialog.send_notification_dialog import SendNotificationDialog
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout

"""
    Unread notification preview boxes' text should appear BOLD.
    Messages should be marked read when the preview is clicked and the full notification is shown.
"""


class NotificationSmall(QListWidgetItem):
    def __init__(self, notification):
        super().__init__()
        self._notification = notification

        if notification.subject is None:
            if notification.unread:
                self.setText("{0} {1}".format("*", "<No Subject>"))
            else:
                self.setText("<No Subject")
        else:
            if notification.unread:
                self.setText("{0} {1}".format("*", notification.subject))
            else:
                self.setText(notification.subject)

    @property
    def id(self) -> str:
        return self._notification.id

    @property
    def unread(self) -> str:
        return self._notification.unread

    @property
    def message(self) -> str:
        return self._notification.message


class NotificationsDash(QtWidgets.QWidget):
    chat_invite_join_requested = pyqtSignal(str, str, str)
    chat_invite_ignore_requested = pyqtSignal(str, str, str)

    def __init__(self, session_id: str, notification_controller, parent=None, show_chat_actions=False):
        super().__init__(parent)

        self.__controller = notification_controller
        self.setObjectName("notifications_dash")
        self.__session_id = session_id
        self.__show_chat_actions = show_chat_actions
        session = SessionFactory.instance().get_session(session_id)
        self.__user_id = session.user_id if session is not None else ""

        self.last_selected_id = None
        self.compose_dialog = None

        dash_layout = QHBoxLayout()
        dash_layout.setContentsMargins(4, 4, 4, 4)
        dash_layout.setSpacing(6)
        self.setLayout(dash_layout)
        dash_sidebar_layout = QVBoxLayout()
        dash_layout.addLayout(dash_sidebar_layout, 1)
        self.compose_button = QPushButton("New Notification", self)
        self.compose_button.clicked.connect(self.compose_notification)
        compose_actions = ButtonFlowLayout()
        compose_actions.addWidget(self.compose_button)
        dash_sidebar_layout.addLayout(compose_actions)
        notif_side_layout = QVBoxLayout()
        dash_layout.addLayout(notif_side_layout, 2)

        notif_list = QListWidget()
        self.notif_list = notif_list
        dash_sidebar_layout.addWidget(notif_list)

        footer_widget = QWidget(self)
        dash_sidebar_layout.addWidget(footer_widget)
        footer_layout_layout = QHBoxLayout()
        footer_widget.setLayout(footer_layout_layout)

        self.text_area = QPlainTextEdit(self)
        notif_side_layout.addWidget(self.text_area)

        button_bar_layout = ButtonFlowLayout()
        notif_side_layout.addLayout(button_bar_layout)

        self.delete_button = QPushButton(self)
        self.delete_button.setText("Delete")
        button_bar_layout.addWidget(self.delete_button)
        self.delete_button.clicked.connect(self.delete_notification)

        self.mark_unread_button = QPushButton(self)
        self.mark_unread_button.setText("Mark Un-read")
        button_bar_layout.addWidget(self.mark_unread_button)
        self.mark_unread_button.clicked.connect(self.mark_notification_unread)

        self.approve_button = QPushButton(self)
        self.approve_button.setText("Approve")
        button_bar_layout.addWidget(self.approve_button)
        self.approve_button.setVisible(False)
        self.approve_button.clicked.connect(self.approve_access_request)

        self.reject_button = QPushButton(self)
        self.reject_button.setText("Reject")
        button_bar_layout.addWidget(self.reject_button)
        self.reject_button.setVisible(False)
        self.reject_button.clicked.connect(self.reject_access_request)

        self.join_chat_room_button = QPushButton("Join Chat Room", self)
        self.join_chat_room_button.setVisible(False)
        button_bar_layout.addWidget(self.join_chat_room_button)
        self.join_chat_room_button.clicked.connect(self.join_chat_room)

        self.ignore_chat_invite_button = QPushButton("Ignore Invite", self)
        self.ignore_chat_invite_button.setVisible(False)
        button_bar_layout.addWidget(self.ignore_chat_invite_button)
        self.ignore_chat_invite_button.clicked.connect(self.ignore_chat_invite)

        unread_count = 0
        total_count = 0
        unread_notif_count_label = QLabel("Unread: {0}".format(unread_count), self)
        footer_layout_layout.addWidget(unread_notif_count_label)
        total_notif_count_label = QLabel("Total: {0}".format(total_count), self)
        footer_layout_layout.addWidget(total_notif_count_label)

        notif_list.currentItemChanged.connect(self.notification_selection_changed)

        (SessionFactory.instance().get_session(session_id).notification_model.
         notification_model_changed.connect(self.notification_change, Qt.QueuedConnection))
        self.notification_selection_changed()

        self.setWindowTitle("Notifications")
        self.resize(720, 300)
        notif_list.setMinimumSize(120, 50)
        self.text_area.setMinimumSize(160, 50)

    def compose_notification(self):
        if self.compose_dialog is None:
            self.compose_dialog = SendNotificationDialog(self.__session_id, self.__controller, self)
        elif not self.compose_dialog.isVisible():
            self.compose_dialog.load_recipients()
        self.compose_dialog.show()
        self.compose_dialog.raise_()
        self.compose_dialog.activateWindow()

    @pyqtSlot()
    def approve_access_request(self):
        self.access_request_reviewed(True)

    @pyqtSlot()
    def reject_access_request(self):
        self.access_request_reviewed(False)

    def access_request_reviewed(self, is_approved):
        self.approve_button.setVisible(False)
        self.reject_button.setVisible(False)

        message = self.notif_list.currentItem().message
        tokens = message.split("\n\n")
        first_name = tokens[0][len("First Name: "):]
        last_name = tokens[1][len("Last Name: "):]
        email = tokens[2][len("eMail Address: "):]

        self.notif_list.currentItem().setText(self.notif_list.currentItem().text() + " (responded)")
        self.__controller.access_notification_reviewed(self.__session_id, self.notif_list.currentItem().id, first_name, last_name,
                                                       email, is_approved)

    @pyqtSlot()
    def mark_notification_unread(self):
        if self.notif_list.currentItem() is not None and str(self.notif_list.currentItem().id).startswith("local:"):
            return
        if self.notif_list.currentItem() is not None and not self.notif_list.currentItem().unread:
            self.__controller.mark_notification(
                self.__session_id, self.notif_list.currentItem().id, self.__user_id, True)

    @pyqtSlot()
    def delete_notification(self):
        if self.notif_list.currentItem() is not None:
            if str(self.notif_list.currentItem().id).startswith("local:"):
                SessionFactory.instance().get_session(self.__session_id).notification_model.dismiss_temporary_alert()
                return
            self.__controller.delete_notifications(
                self.__session_id, self.notif_list.currentItem().id, self.__user_id)

    @pyqtSlot()
    def join_chat_room(self):
        notification = self.notif_list.currentItem()
        invite = self.__chat_invite(notification)
        if invite is not None:
            self.join_chat_room_button.setEnabled(False)
            self.ignore_chat_invite_button.setEnabled(False)
            self.chat_invite_join_requested.emit(
                self.__session_id, str(invite["roomId"]), str(notification.id))

    @pyqtSlot()
    def ignore_chat_invite(self):
        notification = self.notif_list.currentItem()
        invite = self.__chat_invite(notification)
        if invite is not None:
            self.join_chat_room_button.setEnabled(False)
            self.ignore_chat_invite_button.setEnabled(False)
            self.chat_invite_ignore_requested.emit(
                self.__session_id, str(invite["roomId"]), str(notification.id))

    def enable_chat_invite_actions(self):
        self.join_chat_room_button.setEnabled(True)
        self.ignore_chat_invite_button.setEnabled(True)

    # todo -- convert this into a mapper where source and target fields are mapped and reflected to populate
    #  will map the response field to the UI widget.
    @pyqtSlot()
    def notification_change(self):
        session = SessionFactory.instance().get_session(self.__session_id)
        if session is None:
            return
        received_notifications = session.notification_model.contents
        self.notif_list.clear()
        self.text_area.clear()
        if received_notifications is not None:
            for notification in received_notifications:
                self.notif_list.addItem(NotificationSmall(notification))
        if self.last_selected_id is not None:
            id_found = False
            for i in range(0, self.notif_list.count()):
                if self.notif_list.item(i).id == self.last_selected_id:
                    self.notif_list.setCurrentRow(i)
                    id_found = True
            if not id_found:
                self.notif_list.setCurrentRow(0)
        elif self.notif_list.count() > 0:
            # Preserve prior behavior where the first row becomes the active selection.
            self.notif_list.setCurrentRow(0)

    def notification_selection_changed(self):
        if not self.isVisible():
            return
        skip_mark = False
        if self.notif_list.currentItem() is not None:
            if self.last_selected_id == self.notif_list.currentItem().id:
                skip_mark = True
            self.last_selected_id = self.notif_list.currentItem().id

        if self.notif_list is None or len(self.notif_list) == 0 or self.notif_list.currentItem() is None:
            return

        is_temporary = str(self.notif_list.currentItem().id).startswith("local:")
        self.mark_unread_button.setEnabled(not is_temporary)
        self.delete_button.setText("Dismiss" if is_temporary else "Delete")
        if not skip_mark and self.notif_list.currentItem().unread and not is_temporary:
            self.__controller.mark_notification(
                self.__session_id, self.notif_list.currentItem().id, self.__user_id, False)
            # Keep the server state synchronized after read transitions.
            self.__controller.request_notifications(self.__session_id, self.__user_id)

        if self.notif_list.currentItem().text().find("Request for Access") > -1 and \
                self.notif_list.currentItem().text().find(" (responded)") == -1:
            self.approve_button.setVisible(True)
            self.reject_button.setVisible(True)
        else:
            self.approve_button.setVisible(False)
            self.reject_button.setVisible(False)

        is_chat_invite = (self.__show_chat_actions
                          and self.__chat_invite(self.notif_list.currentItem()) is not None)
        self.join_chat_room_button.setVisible(is_chat_invite)
        self.ignore_chat_invite_button.setVisible(is_chat_invite)
        self.join_chat_room_button.setEnabled(True)
        self.ignore_chat_invite_button.setEnabled(True)
        self.text_area.setPlainText(self.notif_list.currentItem().message)

    def showEvent(self, event):
        super().showEvent(event)
        self.notification_selection_changed()

    @staticmethod
    def __chat_invite(notification):
        if notification is None:
            return None
        try:
            metadata = json.loads(notification.message)
        except (TypeError, json.JSONDecodeError):
            return None
        if (isinstance(metadata, dict) and metadata.get("type") == "chat_invite"
                and isinstance(metadata.get("roomName"), str) and metadata["roomName"].strip()
                and type(metadata.get("roomId")) is int and metadata["roomId"] > 0):
            return metadata
        return None
