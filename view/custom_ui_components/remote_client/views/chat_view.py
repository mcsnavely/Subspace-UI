from PyQt5.QtWidgets import QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QListWidget, QTreeWidget, QTextEdit, \
    QLineEdit, QAbstractItemView

from controller.client_controller import ClientController
from view.custom_ui_components.remote_client.views.base_view import BaseView


class ChatView(BaseView):
    def __init__(self, session_id: str, client_controller: ClientController):
        super().__init__(session_id, client_controller)

        main_layout = QVBoxLayout()
        self.setLayout(main_layout)

        top_row_layout = QHBoxLayout()
        main_layout.addLayout(top_row_layout)

        user_list = QListWidget(self)
        user_list.setMaximumWidth(240)
        message_list = QListWidget(self)

        top_row_layout.addWidget(user_list)
        top_row_layout.addWidget(message_list)

        bottom_row_layout = QVBoxLayout()

        chat_message_input = QTextEdit(self)
        chat_message_input.setMaximumHeight(60)
        send_button = QPushButton("Send")
        send_button.setMaximumWidth(120)

        bottom_row_layout.addWidget(chat_message_input)
        bottom_row_layout.addWidget(send_button)
        main_layout.addLayout(bottom_row_layout)


