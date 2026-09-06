from PyQt5.QtWidgets import QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QListWidget, QListWidgetItem, QTreeWidget, QTextEdit, QSizePolicy
from PyQt5.QtCore import pyqtSlot, Qt

from controller.client_controller import ClientController
from controller.messaging_controller import MessagingController
from controller.services.session.session_factory import SessionFactory
from view.custom_ui_components.remote_client.views.base_view import BaseView
from view.dialog.add_topic_dialog import AddTopicDialog
from view.dialog.edit_topic_dialog import EditTopicDialog


class MessagingView(BaseView):
    def __init__(self, session_id: str, client_controller: ClientController,
                 messaging_controller: MessagingController):
        super().__init__(session_id, client_controller)
        self.__messaging_controller = messaging_controller
        self.topics_list = QListWidget(self)
        self.topics_list.setSelectionMode(QListWidget.SingleSelection)
        self.topics_list.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.topics_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.topics_list.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.topics_list.itemSelectionChanged.connect(self.topic_selection_changed)
        self.add_topic_dialog = AddTopicDialog()
        self.add_topic_dialog.add_topic_ok.connect(self.add_topic)
        self.edit_topic_dialog = EditTopicDialog()
        self.edit_topic_dialog.edit_topic_ok.connect(self.edit_topic)

        session = SessionFactory.instance().get_session(session_id)
        messaging_controller.register_session(session)
        session.topics_model.topics_model_changed.connect(self.topics_changed)

        main_layout = QVBoxLayout()
        self.setLayout(main_layout)

        top_row_layout = QHBoxLayout()
        main_layout.addLayout(top_row_layout)

        topics_label = QLabel("Discussion Topics")

        new_topic_button = QPushButton("New Topic")
        new_topic_button.clicked.connect(self.add_topic_dialog.show)
        self.edit_topic_button = QPushButton("Edit Topic")
        self.edit_topic_button.setEnabled(False)
        self.edit_topic_button.clicked.connect(self.open_edit_topic_dialog)
        self.remove_topic_button = QPushButton("Remove Topic")
        self.remove_topic_button.setEnabled(False)
        self.remove_topic_button.clicked.connect(self.remove_topic)
        topics_button_layout = QHBoxLayout()
        topics_button_layout.addWidget(new_topic_button)
        topics_button_layout.addWidget(self.edit_topic_button)
        topics_button_layout.addWidget(self.remove_topic_button)

        discussion_vlayout = QVBoxLayout()
        discussion_vlayout.addWidget(topics_label)
        discussion_vlayout.addWidget(self.topics_list)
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

    @pyqtSlot()
    def topics_changed(self):
        self.topics_list.clear()
        topics = sorted(self.session.topics_model.contents, key=lambda topic: topic.name.casefold())
        for topic in topics:
            item = QListWidgetItem(topic.name)
            item.setData(Qt.UserRole, topic.id)
            self.topics_list.addItem(item)
        self.topic_selection_changed()

    @pyqtSlot()
    def topic_selection_changed(self):
        has_single_selection = len(self.topics_list.selectedItems()) == 1
        self.edit_topic_button.setEnabled(has_single_selection)
        self.remove_topic_button.setEnabled(has_single_selection)

    @pyqtSlot()
    def add_topic(self):
        self.__messaging_controller.add_topic(
            self._session_id, self.add_topic_dialog.name_input.text().strip())

    @pyqtSlot()
    def remove_topic(self):
        selected_items = self.topics_list.selectedItems()
        if len(selected_items) == 1:
            self.__messaging_controller.delete_topic(
                self._session_id, selected_items[0].data(Qt.UserRole))

    @pyqtSlot()
    def open_edit_topic_dialog(self):
        selected_items = self.topics_list.selectedItems()
        if len(selected_items) == 1:
            self.edit_topic_dialog.open_for_topic(selected_items[0].text())

    @pyqtSlot()
    def edit_topic(self):
        selected_items = self.topics_list.selectedItems()
        if len(selected_items) == 1:
            self.__messaging_controller.update_topic(
                self._session_id, selected_items[0].data(Qt.UserRole),
                self.edit_topic_dialog.name_input.text().strip())


