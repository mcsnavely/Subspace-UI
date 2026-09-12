from PyQt5.QtWidgets import QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QListWidget, QListWidgetItem, QTreeWidget, QTreeWidgetItem, QTextEdit, QSizePolicy, QLineEdit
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
        session.messages_model.messages_model_changed.connect(self.messages_changed)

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
        self.threads_tree = QTreeWidget(self)
        self.threads_tree.setHeaderHidden(True)
        self.threads_tree.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.threads_tree.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.threads_tree.itemSelectionChanged.connect(self.thread_selection_changed)
        threads_vlayout.addWidget(self.threads_tree)
        threads_vlayout.addWidget(QLabel("Messages"))
        self.messages_list = QListWidget(self)
        self.messages_list.setSelectionMode(QListWidget.SingleSelection)
        self.messages_list.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.messages_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.messages_list.itemSelectionChanged.connect(self.message_selection_changed)
        threads_vlayout.addWidget(self.messages_list)
        top_row_layout.addLayout(threads_vlayout)

        bottom_row_layout = QVBoxLayout()
        message_content_button_row = QHBoxLayout()

        message_content = QTextEdit(self)
        self.message_title = QLineEdit(self)
        self.message_title.setPlaceholderText("Message title")
        self.message_content = message_content
        message_content.setMinimumHeight(300)
        message_content.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        message_content.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        message_content.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.message_title.setEnabled(False)
        message_content.setEnabled(False)
        self.new_message_button = QPushButton("New Message")
        self.new_message_button.setEnabled(False)
        self.new_message_button.clicked.connect(self.add_message)
        self.edit_message_button = QPushButton("Edit Message")
        self.edit_message_button.setEnabled(False)
        self.remove_message_button = QPushButton("Remove Message")
        self.remove_message_button.setEnabled(False)

        message_content_button_row.addWidget(self.new_message_button)
        message_content_button_row.addWidget(self.edit_message_button)
        message_content_button_row.addWidget(self.remove_message_button)

        bottom_row_layout.addWidget(self.message_title)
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
        self.message_title.setEnabled(has_single_selection)
        self.message_content.setEnabled(has_single_selection)
        self.new_message_button.setEnabled(has_single_selection)
        self.edit_message_button.setEnabled(has_single_selection)
        self.remove_message_button.setEnabled(has_single_selection)
        self.threads_tree.clear()
        self.messages_list.clear()
        self.message_title.clear()
        self.message_content.clear()
        if has_single_selection:
            self.__messaging_controller.get_messages_by_topic(
                self._session_id, self.topics_list.selectedItems()[0].data(Qt.UserRole))

    @pyqtSlot()
    def messages_changed(self):
        self.threads_tree.clear()
        self.messages_list.clear()
        thread_messages = {}
        default_thread_name = self.topics_list.currentItem().text() \
            if self.topics_list.currentItem() else ""
        for message in self.session.messages_model.contents or []:
            thread_name = self._thread_name_for_message(message, default_thread_name)
            thread_messages.setdefault(thread_name, []).append(message)

        for thread_name, messages in thread_messages.items():
            item = QTreeWidgetItem([thread_name])
            item.setData(0, Qt.UserRole, messages)
            self.threads_tree.addTopLevelItem(item)

        if self.threads_tree.topLevelItemCount() > 0:
            self.threads_tree.setCurrentItem(self.threads_tree.topLevelItem(0))

    @staticmethod
    def _thread_name_for_message(message, default_thread_name):
        thread = message.get("thread")
        if isinstance(thread, dict):
            return thread.get("name", default_thread_name)
        return message.get("threadName") or message.get("thread_name") \
            or thread or message.get("name") or default_thread_name

    @pyqtSlot()
    def thread_selection_changed(self):
        self.messages_list.clear()
        selected_items = self.threads_tree.selectedItems()
        if len(selected_items) != 1:
            self.message_title.clear()
            self.message_content.clear()
            return
        for message in selected_items[0].data(0, Qt.UserRole) or []:
            item = QListWidgetItem(message.get("title", ""))
            item.setData(Qt.UserRole, message)
            self.messages_list.addItem(item)
        if self.messages_list.count() > 0:
            self.messages_list.setCurrentRow(0)

    @pyqtSlot()
    def message_selection_changed(self):
        selected_items = self.messages_list.selectedItems()
        if len(selected_items) != 1:
            self.message_title.clear()
            self.message_content.clear()
            return
        message = selected_items[0].data(Qt.UserRole)
        self.message_title.setText(message.get("title", ""))
        self.message_content.setPlainText(message.get("body", ""))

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

    @pyqtSlot()
    def add_message(self):
        selected_items = self.topics_list.selectedItems()
        title = self.message_title.text().strip()
        body = self.message_content.toPlainText().strip()
        if len(selected_items) == 1 and title and body:
            self.__messaging_controller.add_message(
                self._session_id, selected_items[0].data(Qt.UserRole),
                self.session.user_id, title, body)


