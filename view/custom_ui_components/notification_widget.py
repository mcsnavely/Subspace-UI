from PyQt5 import QtWidgets
from PyQt5.QtWidgets import QHBoxLayout, QWidget, QLabel, QVBoxLayout, QListWidgetItem, \
    QListWidget, QPlainTextEdit, QPushButton

"""
    Unread notification preview boxes' text should appear BOLD.
    Messages should be marked read when the preview is clicked and the full notification is shown.
"""


class NotificationSmall(QListWidgetItem):
    def __init__(self, text=None, unread=True):
        super().__init__()

        if text is None:
            if unread:
                self.setText("{0} {1}".format("*", "Sample notification text here"))
            else:
                self.setText("Sample notification text here")
        else:
            if unread:
                self.setText("{0} {1}".format("*", text))
            else:
                self.setText(text)


class NotificationsDash(QtWidgets.QWidget):
    style = """
    QListWidget::item {
        background-color: black;
        display: inline-block;
        color: white;
    }
    QListWidget::item::hover {
        background-color: #84c743;
        color: black;
    }
    QLabel {
        color: white;
    }        
    """

    def __init__(self, notification_controller):
        super().__init__()

        self.__controller = notification_controller
        self.setObjectName("notifications_dash")
        self.setMinimumSize(800, 200)
        self.setMaximumSize(1024, 800)
        self.setStyleSheet(NotificationsDash.style)
        self.setWindowTitle("Notifications")

        dash_layout = QHBoxLayout(self)
        self.setLayout(dash_layout)
        dash_sidebar_layout = QVBoxLayout(self)
        dash_layout.addLayout(dash_sidebar_layout)
        notif_side_layout = QVBoxLayout(self)
        dash_layout.addLayout(notif_side_layout)

        notif_list = QListWidget()
        notif_list.setMinimumSize(150, 50)
        notif_list.setMaximumSize(600, 800)
        dash_sidebar_layout.addWidget(notif_list)

        footer_widget = QWidget(self)
        footer_widget.setMinimumSize(190, 40)
        dash_sidebar_layout.addWidget(footer_widget)
        footer_layout_layout = QHBoxLayout(self)
        footer_widget.setLayout(footer_layout_layout)

        self.text_area = QPlainTextEdit(self)
        self.text_area.setMinimumSize(600, 50)
        notif_side_layout.addWidget(self.text_area)

        button_bar_layout = QHBoxLayout(self)
        notif_side_layout.addLayout(button_bar_layout)

        self.delete_button = QPushButton(self)
        self.delete_button.setText("Delete")
        button_bar_layout.addWidget(self.delete_button)

        self.create_button = QPushButton(self)
        self.create_button.setText("Create")
        button_bar_layout.addWidget(self.create_button)

        self.mark_unread_button = QPushButton(self)
        self.mark_unread_button.setText("Mark Un-read")
        button_bar_layout.addWidget(self.mark_unread_button)

        unread_count = 0
        total_count = 0
        unread_notif_count_label = QLabel("Unread: {0}".format(unread_count), self)
        footer_layout_layout.addWidget(unread_notif_count_label)
        total_notif_count_label = QLabel("Total: {0}".format(total_count), self)
        footer_layout_layout.addWidget(total_notif_count_label)

        # ----- TEST DATA -----
        notif_list.addItem(NotificationSmall(text="User requesting access", unread=False))
        notif_list.addItem(NotificationSmall(unread=False))
        notif_list.addItem(NotificationSmall(text="User requesting access"))
        notif_list.addItem(NotificationSmall(unread=False))
        notif_list.addItem(NotificationSmall(unread=False))
        notif_list.addItem(NotificationSmall(unread=False))
        notif_list.addItem(NotificationSmall(unread=False))
        notif_list.addItem(NotificationSmall(unread=False))
        notif_list.addItem(NotificationSmall(unread=False))
        notif_list.addItem(NotificationSmall(unread=False))
        notif_list.addItem(NotificationSmall(unread=False))
        notif_list.addItem(NotificationSmall(unread=False))
        notif_list.addItem(NotificationSmall(unread=False))
        notif_list.addItem(NotificationSmall(unread=False))
