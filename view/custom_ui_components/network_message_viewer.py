from PyQt5 import QtWidgets
from PyQt5.QtCore import pyqtSlot
from PyQt5.QtWidgets import QHBoxLayout, QWidget, QLabel, QVBoxLayout, QListWidgetItem, \
    QListWidget, QPlainTextEdit, QPushButton, QCheckBox


class NetworkMessageViewer(QtWidgets.QWidget):

    def __init__(self):
        super().__init__()

        self.setMinimumSize(1024, 800)
        self.setMaximumSize(1024, 800)
        self.setWindowTitle("Network Messages")
        self.last_selected_id = None

        dash_layout = QHBoxLayout()
        self.setLayout(dash_layout)
        dash_sidebar_layout = QVBoxLayout()
        dash_layout.addLayout(dash_sidebar_layout)
        notif_side_layout = QVBoxLayout()
        dash_layout.addLayout(notif_side_layout)

        message_list = QListWidget()
        self.message_list = message_list
        message_list.setMinimumSize(150, 50)
        message_list.setMaximumSize(600, 800)
        dash_sidebar_layout.addWidget(message_list)

        incoming_checkbox = QCheckBox()
        incoming_checkbox.setText("Incoming Messages")
        dash_sidebar_layout.addWidget(incoming_checkbox)

        outgoing_checkbox = QCheckBox()
        outgoing_checkbox.setText("Outgoing Messages")
        dash_sidebar_layout.addWidget(outgoing_checkbox)

        footer_widget = QWidget(self)
        footer_widget.setMinimumSize(190, 40)
        dash_sidebar_layout.addWidget(footer_widget)
        footer_layout_layout = QHBoxLayout()
        footer_widget.setLayout(footer_layout_layout)

        self.text_area = QPlainTextEdit(self)
        self.text_area.setMinimumSize(600, 50)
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

        message_list.currentItemChanged.connect(self.message_selection_changed)
        # self.__controller.messages_model.network_messages_model_changed.connect(self.messages_changed)
        # self.message_selection_changed()

    @pyqtSlot()
    def approve_access_request(self):
        self.access_request_reviewed(True)

    @pyqtSlot()
    def reject_access_request(self):
        self.access_request_reviewed(False)

    def access_request_reviewed(self, is_approved):
        self.approve_button.setVisible(False)
        self.reject_button.setVisible(False)

        message = self.message_list.currentItem().message
        tokens = message.split("\n\n")
        first_name = tokens[0][len("First Name: "):]
        last_name = tokens[1][len("Last Name: "):]
        email = tokens[2][len("eMail Address: "):]

        self.message_list.currentItem().setText(self.message_list.currentItem().text() + " (responded)")
        self.__controller.access_notification_reviewed(self.message_list.currentItem().id, first_name, last_name,
                                                       email, is_approved)

    @pyqtSlot()
    def mark_notification_unread(self):
        if self.message_list.currentItem() is not None and not self.message_list.currentItem().unread:
            self.__controller.mark_notification(self.message_list.currentItem().id, "8", True)

    @pyqtSlot()
    def delete_notification(self):
        if self.message_list.currentItem() is not None:
            self.__controller.delete_notifications(self.message_list.currentItem().id, "8")

    # todo -- convert this into a mapper where source and target fields are mapped and reflected to populate
    #  will map the response field to the UI widget.
    @pyqtSlot()
    def messages_changed(self):
        received_notifications = self.__controller.messages_model.contents
        self.message_list.clear()
        self.text_area.clear()
        if received_notifications is not None:
            for notification in received_notifications:
                self.message_list.addItem(None) # fixme: message
        if self.last_selected_id is not None:
            id_found = False
            for i in range(0, self.message_list.count()):
                if self.message_list.item(i).id == self.last_selected_id:
                    self.message_list.setCurrentRow(i)
                    id_found = True
            if not id_found:
                self.message_list.setCurrentRow(0)

    def message_selection_changed(self):
        skip_mark = False
        if self.message_list.currentItem() is not None:
            if self.last_selected_id == self.message_list.currentItem().id:
                skip_mark = True
            self.last_selected_id = self.message_list.currentItem().id

        if self.message_list is None or len(self.message_list) == 0 or self.message_list.currentItem() is None:
            return

        if not skip_mark and self.message_list.currentItem().unread:
            self.__controller.mark_notification(self.message_list.currentItem().id, "8", False)

        if self.message_list.currentItem().text().find("Request for Access") > -1 and \
                self.message_list.currentItem().text().find(" (responded)") == -1:
            self.approve_button.setVisible(True)
            self.reject_button.setVisible(True)
        else:
            self.approve_button.setVisible(False)
            self.reject_button.setVisible(False)

        self.text_area.setPlainText(self.message_list.currentItem().message)
