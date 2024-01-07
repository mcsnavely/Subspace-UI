from PyQt5.QtWidgets import QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QListWidget, QTreeWidget, QTextEdit

from controller.client_controller import ClientController
from view.custom_ui_components.remote_client.views.base_view import BaseView


class MessagingView(BaseView):
    def __init__(self, session_id: str, client_controller: ClientController):
        super().__init__(session_id, client_controller)

        main_layout = QVBoxLayout()
        self.setLayout(main_layout)

        top_row_layout = QHBoxLayout()
        main_layout.addLayout(top_row_layout)

        topics_label = QLabel("Discussion Topics")
        topics_list = QListWidget(self)

        new_topic_button = QPushButton("New Topic")
        edit_topic_button = QPushButton("Edit Topic")
        remove_topic_button = QPushButton("Remove Topic")
        topics_button_layout = QHBoxLayout()
        topics_button_layout.addWidget(new_topic_button)
        topics_button_layout.addWidget(edit_topic_button)
        topics_button_layout.addWidget(remove_topic_button)

        discussion_vlayout = QVBoxLayout()
        discussion_vlayout.addWidget(topics_label)
        discussion_vlayout.addWidget(topics_list)
        discussion_vlayout.addLayout(topics_button_layout)
        top_row_layout.addLayout(discussion_vlayout)

        threads_vlayout = QVBoxLayout()
        threads_vlayout.addWidget(QLabel("Threads"))
        threads_tree = QTreeWidget(self)
        threads_vlayout.addWidget(threads_tree)
        top_row_layout.addLayout(threads_vlayout)

        bottom_row_layout = QVBoxLayout()
        message_content_button_row = QHBoxLayout()

        message_content = QTextEdit(self)
        new_message_button = QPushButton("New Message")
        edit_message_button = QPushButton("Edit Message")
        remove_message_button = QPushButton("Remove Message")

        message_content_button_row.addWidget(new_message_button)
        message_content_button_row.addWidget(edit_message_button)
        message_content_button_row.addWidget(remove_message_button)

        bottom_row_layout.addWidget(message_content)
        bottom_row_layout.addLayout(message_content_button_row)

        main_layout.addLayout(bottom_row_layout)


