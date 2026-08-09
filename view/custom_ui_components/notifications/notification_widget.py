from PyQt5 import QtWidgets
from PyQt5.QtCore import pyqtSlot, Qt
from PyQt5.QtWidgets import QHBoxLayout, QWidget, QLabel, QVBoxLayout, QListWidgetItem, \
    QListWidget, QPlainTextEdit, QPushButton

from controller.services.session.session_factory import SessionFactory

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

    def __init__(self, session_id: str, notification_controller, parent=None):
        super().__init__(parent)

        self.__controller = notification_controller
        self.setObjectName("notifications_dash")
        self.__session_id = session_id

        self.last_selected_id = None

        dash_layout = QHBoxLayout()
        self.setLayout(dash_layout)
        dash_sidebar_layout = QVBoxLayout()
        dash_layout.addLayout(dash_sidebar_layout)
        notif_side_layout = QVBoxLayout()
        dash_layout.addLayout(notif_side_layout)

        notif_list = QListWidget()
        self.notif_list = notif_list
        dash_sidebar_layout.addWidget(notif_list)

        footer_widget = QWidget(self)
        dash_sidebar_layout.addWidget(footer_widget)
        footer_layout_layout = QHBoxLayout()
        footer_widget.setLayout(footer_layout_layout)

        self.text_area = QPlainTextEdit(self)
        notif_side_layout.addWidget(self.text_area)

        button_bar_layout = QHBoxLayout()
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

        if parent is None:
            self.setMinimumSize(800, 200)
            self.setMaximumSize(1024, 800)
            self.setWindowTitle("Notifications")
            notif_list.setMinimumSize(150, 50)
            notif_list.setMaximumSize(600, 800)
            footer_widget.setMinimumSize(190, 40)
            self.text_area.setMinimumSize(600, 50)
        else:
            self.setMinimumSize(1024, 600)
            self.setMaximumSize(2048, 1600)
            notif_list.setMinimumSize(150, 50)
            notif_list.setMaximumSize(600, 800)
            footer_widget.setMinimumSize(190, 40)
            self.text_area.setMinimumSize(600, 50)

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
        if self.notif_list.currentItem() is not None and not self.notif_list.currentItem().unread:
            self.__controller.mark_notification(self.__session_id, self.notif_list.currentItem().id, "8", True)

    @pyqtSlot()
    def delete_notification(self):
        if self.notif_list.currentItem() is not None:
            self.__controller.delete_notifications(self.__session_id, self.notif_list.currentItem().id, "8")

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
        skip_mark = False
        if self.notif_list.currentItem() is not None:
            if self.last_selected_id == self.notif_list.currentItem().id:
                skip_mark = True
            self.last_selected_id = self.notif_list.currentItem().id

        if self.notif_list is None or len(self.notif_list) == 0 or self.notif_list.currentItem() is None:
            return

        if not skip_mark and self.notif_list.currentItem().unread:
            self.__controller.mark_notification(self.__session_id, self.notif_list.currentItem().id, "8", False)
            # Keep the server state synchronized after read transitions.
            self.__controller.request_notifications(self.__session_id, "8")

        if self.notif_list.currentItem().text().find("Request for Access") > -1 and \
                self.notif_list.currentItem().text().find(" (responded)") == -1:
            self.approve_button.setVisible(True)
            self.reject_button.setVisible(True)
        else:
            self.approve_button.setVisible(False)
            self.reject_button.setVisible(False)

        self.text_area.setPlainText(self.notif_list.currentItem().message)
