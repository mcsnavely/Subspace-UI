# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6.QtWidgets import (
    QCheckBox, QHeaderView, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QMessageBox, QPushButton, QSizePolicy, QSplitter, QTextEdit, QToolButton,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)
from PyQt6.QtCore import pyqtSlot, Qt

from controller.client_controller import ClientController
from controller.messaging_controller import MessagingController
from controller.services.session.session_factory import SessionFactory
from view.custom_ui_components.remote_client.views.base_view import BaseView
from view.dialog.add_topic_dialog import AddTopicDialog
from view.dialog.edit_topic_dialog import EditTopicDialog
from view.dialog.new_message_dialog import NewMessageDialog
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout
from view.custom_ui_components.custom_ui_controls.compact_layout import compact_layout


class MessagingView(BaseView):
    def __init__(self, session_id: str, client_controller: ClientController,
                 messaging_controller: MessagingController):
        super().__init__(session_id, client_controller)
        self.__messaging_controller = messaging_controller
        self.topics_list = QListWidget(self)
        self.topics_list.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        self.topics_list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.topics_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.topics_list.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.topics_list.itemSelectionChanged.connect(self.topic_selection_changed)
        self.add_topic_dialog = AddTopicDialog()
        self.add_topic_dialog.add_topic_ok.connect(self.add_topic)
        self.edit_topic_dialog = EditTopicDialog()
        self.edit_topic_dialog.edit_topic_ok.connect(self.edit_topic)
        self.new_message_dialog = NewMessageDialog()
        self.new_message_dialog.new_message_ok.connect(self.send_new_message)
        self.message_save_error_dialog = None
        self.message_delete_error_dialog = None
        self._editing_message_id = None
        self._editing_thread_id = None

        session = SessionFactory.instance().get_session(session_id)
        session.topics_model.topics_model_changed.connect(self.topics_changed)
        session.messages_model.messages_model_changed.connect(self.messages_changed)
        session.messages_model.unread_state_changed.connect(self.unread_state_changed)
        messaging_controller.read_tracking_error.connect(self.read_tracking_failed)
        messaging_controller.message_delete_error.connect(self.message_delete_failed)
        session.users_model.user_model_changed.connect(self.recipient_users_changed)

        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(4, 4, 4, 4)
        main_layout.setSpacing(4)
        self.setLayout(main_layout)
        self.read_status_label = QLabel(self)
        self.read_status_label.setWordWrap(True)
        main_layout.addWidget(self.read_status_label)

        toolbar = QHBoxLayout()
        board_title = QLabel("Message Board")
        board_title.setObjectName("forum_heading")
        toolbar.addWidget(board_title, 1)
        self.navigation_toggle = QToolButton(self)
        self.navigation_toggle.setText("Browse")
        self.navigation_toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.navigation_toggle.setArrowType(Qt.ArrowType.DownArrow)
        self.navigation_toggle.setToolTip("Collapse message navigation")
        self.navigation_toggle.setAccessibleName("Collapse message navigation")
        self.navigation_toggle.clicked.connect(self.toggle_navigation)
        toolbar.addWidget(self.navigation_toggle)
        main_layout.addLayout(toolbar)

        self.content_splitter = QSplitter(Qt.Orientation.Vertical, self)
        self.navigation_splitter = QSplitter(Qt.Orientation.Horizontal, self.content_splitter)
        self.thread_messages_splitter = QSplitter(Qt.Orientation.Vertical)
        for splitter in (self.content_splitter, self.navigation_splitter, self.thread_messages_splitter):
            splitter.setChildrenCollapsible(False)
            splitter.setHandleWidth(5)
        main_layout.addWidget(self.content_splitter, 1)
        self.topics_panel = QWidget()
        self.navigation_splitter.addWidget(self.topics_panel)
        self.navigation_splitter.addWidget(self.thread_messages_splitter)

        topics_label = QLabel("Topics")
        topics_label.setProperty("forumSection", True)

        new_topic_button = QPushButton("New")
        self.new_topic_button = new_topic_button
        new_topic_button.setToolTip("New topic")
        new_topic_button.setAccessibleName("New topic")
        new_topic_button.clicked.connect(self.add_topic_dialog.show)
        self.edit_topic_button = QPushButton("Edit")
        self.edit_topic_button.setToolTip("Edit selected topic")
        self.edit_topic_button.setAccessibleName("Edit topic")
        self.edit_topic_button.setEnabled(False)
        self.edit_topic_button.clicked.connect(self.open_edit_topic_dialog)
        self.remove_topic_button = QPushButton("Remove")
        self.remove_topic_button.setToolTip("Remove selected topic")
        self.remove_topic_button.setAccessibleName("Remove topic")
        self.remove_topic_button.setEnabled(False)
        self.remove_topic_button.clicked.connect(self.remove_topic)
        topics_button_layout = ButtonFlowLayout()
        topics_button_layout.setSpacing(3)
        topics_button_layout.addWidget(new_topic_button)
        topics_button_layout.addWidget(self.edit_topic_button)
        topics_button_layout.addWidget(self.remove_topic_button)

        discussion_vlayout = QVBoxLayout(self.topics_panel)
        discussion_vlayout.setContentsMargins(0, 0, 0, 0)
        discussion_vlayout.setSpacing(3)
        discussion_vlayout.addWidget(topics_label)
        discussion_vlayout.addWidget(self.topics_list)
        discussion_vlayout.addLayout(topics_button_layout)

        self.threads_panel = QWidget()
        threads_vlayout = QVBoxLayout(self.threads_panel)
        threads_vlayout.setContentsMargins(0, 0, 0, 0)
        threads_vlayout.setSpacing(3)
        self.threads_tree = QTreeWidget(self)
        self.threads_tree.setHeaderLabels(["Threads", "Posts"])
        header = self.threads_tree.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.threads_tree.setRootIsDecorated(False)
        self.threads_tree.setUniformRowHeights(True)
        self.threads_tree.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.threads_tree.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.threads_tree.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.threads_tree.itemSelectionChanged.connect(self.thread_selection_changed)
        threads_vlayout.addWidget(self.threads_tree)
        self.messages_panel = QWidget()
        messages_layout = QVBoxLayout(self.messages_panel)
        messages_layout.setContentsMargins(0, 0, 0, 0)
        messages_layout.setSpacing(3)
        posts_label = QLabel("Posts in this thread")
        posts_label.setProperty("forumSection", True)
        messages_layout.addWidget(posts_label)
        self.messages_list = QListWidget(self)
        self.messages_list.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        self.messages_list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.messages_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.messages_list.itemSelectionChanged.connect(self.message_selection_changed)
        messages_layout.addWidget(self.messages_list)
        self.thread_messages_splitter.addWidget(self.threads_panel)
        self.thread_messages_splitter.addWidget(self.messages_panel)
        for listing in (self.topics_list, self.threads_tree, self.messages_list):
            listing.setTextElideMode(Qt.TextElideMode.ElideRight)
            listing.setProperty("forumList", True)
        self.topics_list.setUniformItemSizes(True)
        self.messages_list.setUniformItemSizes(True)

        self.reader_panel = QWidget()
        self.reader_panel.setObjectName("forum_reader")
        self.content_splitter.addWidget(self.reader_panel)
        bottom_row_layout = QVBoxLayout(self.reader_panel)
        bottom_row_layout.setContentsMargins(8, 8, 8, 8)
        bottom_row_layout.setSpacing(4)
        post_header = QHBoxLayout()
        self.post_avatar = QLabel()
        self.post_avatar.setObjectName("forum_avatar")
        self.post_avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.post_avatar.setFixedSize(24, 24)
        self.post_avatar.hide()
        self.post_position = QLabel("No post selected")
        self.post_position.setProperty("forumSection", True)
        post_header.addWidget(self.post_avatar)
        post_header.addWidget(self.post_position, 1)
        bottom_row_layout.addLayout(post_header)
        message_content_button_row = ButtonFlowLayout()
        message_content_button_row.setSpacing(3)

        message_content = QTextEdit(self)
        self.message_author_row = QWidget(self)
        author_row_layout = QHBoxLayout(self.message_author_row)
        author_row_layout.setContentsMargins(0, 0, 0, 0)
        author_row_layout.addWidget(QLabel("From:"))
        self.message_author = QLineEdit(self)
        self.message_author.setReadOnly(True)
        author_row_layout.addWidget(self.message_author)
        self.message_recipients_row = QWidget(self)
        recipients_row_layout = QHBoxLayout(self.message_recipients_row)
        recipients_row_layout.setContentsMargins(0, 0, 0, 0)
        recipients_row_layout.addWidget(QLabel("To:"))
        self.message_recipients = QLineEdit(self)
        self.message_recipients.setReadOnly(True)
        recipients_row_layout.addWidget(self.message_recipients)
        # Keep the From/To labels aligned so the To line sits directly under From.
        label_width = max(row.layout().itemAt(0).widget().sizeHint().width()
                          for row in (self.message_author_row, self.message_recipients_row))
        for row in (self.message_author_row, self.message_recipients_row):
            row.layout().itemAt(0).widget().setFixedWidth(label_width)
        self.message_title = QLineEdit(self)
        self.message_title.setObjectName("forum_subject")
        self.message_title.setPlaceholderText("Message title")
        self.message_title.setReadOnly(True)
        self.message_private = QCheckBox("Private", self)
        self.message_private.setToolTip("Checked when the selected message is private")
        # Read-only display: ignore clicks and keyboard focus without greying the checkbox out.
        self.message_private.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.message_private.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.message_private.clicked.connect(
            lambda: self.message_private.setChecked(self._is_private(self._selected_message())))
        self.message_content = message_content
        message_content.setObjectName("forum_body")
        message_content.setPlaceholderText("Select a post to read it here.")
        message_content.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        message_content.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        message_content.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        message_content.setReadOnly(True)
        self.message_title.setEnabled(False)
        message_content.setEnabled(False)
        self.new_message_button = QPushButton("New Message")
        self.new_message_button.setEnabled(False)
        if not self.__has_valid_author_user_id():
            self.new_message_button.setToolTip(
                "Connect to this system with saved user credentials to post messages")
        self.new_message_button.clicked.connect(self.open_new_message_dialog)
        self.reply_message_button = QPushButton("Reply")
        self.reply_message_button.setObjectName("forum_reply")
        self.reply_message_button.setEnabled(False)
        self.reply_message_button.clicked.connect(self.open_reply_message_dialog)
        self.edit_message_button = QPushButton("Edit Message")
        self.edit_message_button.setEnabled(False)
        self.edit_message_button.clicked.connect(self.open_edit_message_dialog)
        self.remove_message_button = QPushButton("Remove Message")
        self.remove_message_button.setEnabled(False)
        self.remove_message_button.clicked.connect(self.remove_message)
        self.delete_message_button = self.remove_message_button
        self._pending_delete_index = None

        message_content_button_row.addWidget(self.new_message_button)
        message_content_button_row.addWidget(self.reply_message_button)
        message_content_button_row.addWidget(self.edit_message_button)
        message_content_button_row.addWidget(self.remove_message_button)

        bottom_row_layout.addWidget(self.message_author_row)
        bottom_row_layout.addWidget(self.message_recipients_row)
        self.message_title_row = QWidget(self)
        title_row_layout = QHBoxLayout(self.message_title_row)
        title_row_layout.setContentsMargins(0, 0, 0, 0)
        title_row_layout.addWidget(self.message_title)
        title_row_layout.addWidget(self.message_private)
        bottom_row_layout.addWidget(self.message_title_row)
        bottom_row_layout.addWidget(message_content, 1)
        bottom_row_layout.addLayout(message_content_button_row)

        self.navigation_splitter.setSizes([180, 260])
        self.thread_messages_splitter.setSizes([80, 80])
        self.content_splitter.setSizes([180, 280])
        self.content_splitter.setStretchFactor(0, 1)
        self.content_splitter.setStretchFactor(1, 2)
        self.setStyleSheet("""
            QLabel#forum_heading { font-size: 16px; font-weight: bold; }
            QLabel[forumSection="true"] { font-weight: bold; padding: 2px 4px; }
            QAbstractItemView[forumList="true"] {
                background: palette(base);
                border: 1px solid palette(mid);
                border-radius: 6px;
            }
            QAbstractItemView[forumList="true"]::item {
                padding: 3px 6px;
                border-bottom: 1px solid palette(midlight);
            }
            QAbstractItemView[forumList="true"]::item:selected {
                background: palette(highlight);
                color: palette(highlighted-text);
            }
            QTreeWidget[forumList="true"] QHeaderView::section {
                background: palette(alternate-base);
                color: palette(text);
                font-weight: bold;
                border: none;
                border-bottom: 1px solid palette(mid);
                padding: 3px 6px;
            }
            QWidget#forum_reader {
                background: palette(base);
                border: 1px solid palette(mid);
                border-radius: 8px;
            }
            QLabel#forum_avatar {
                background: palette(highlight);
                color: palette(highlighted-text);
                border-radius: 12px;
                font-weight: bold;
            }
            QLineEdit#forum_subject {
                font-weight: bold;
                border: none;
                border-bottom: 1px solid palette(mid);
                padding: 3px 0;
            }
            QTextEdit#forum_body { border: none; }
            QPushButton#forum_reply:enabled {
                background: palette(highlight);
                color: palette(highlighted-text);
            }
            QPushButton#forum_reply:enabled:hover, QPushButton#forum_reply:enabled:focus {
                border-color: palette(highlighted-text);
            }
        """)
        compact_layout(self)
        messaging_controller.register_session(session)

    @pyqtSlot()
    def toggle_navigation(self):
        show = self.navigation_splitter.isHidden()
        self.navigation_splitter.setVisible(show)
        self.navigation_toggle.setArrowType(Qt.ArrowType.DownArrow if show else Qt.ArrowType.RightArrow)
        action = "Collapse message navigation" if show else "Expand message navigation"
        self.navigation_toggle.setToolTip(action)
        self.navigation_toggle.setAccessibleName(action)

    @pyqtSlot()
    def topics_changed(self):
        selected = self.topics_list.selectedItems()
        selected_id = selected[0].data(Qt.ItemDataRole.UserRole) if len(selected) == 1 else None
        self.topics_list.clear()
        topics = sorted(self.session.topics_model.contents, key=lambda topic: topic.name.casefold())
        selected_item = None
        for topic in topics:
            item = QListWidgetItem(topic.name)
            item.setToolTip(topic.name)
            item.setData(Qt.ItemDataRole.UserRole, topic.id)
            self._set_unread_font(item, self._topic_unread(topic.id))
            self.topics_list.addItem(item)
            if selected_id is not None and str(topic.id) == str(selected_id):
                selected_item = item
        if selected_item is not None:
            self.topics_list.setCurrentItem(selected_item)
        else:
            self.topic_selection_changed()

    @pyqtSlot()
    def topic_selection_changed(self):
        has_single_selection = len(self.topics_list.selectedItems()) == 1
        self.edit_topic_button.setEnabled(has_single_selection)
        self.remove_topic_button.setEnabled(has_single_selection)
        self.message_title.setEnabled(has_single_selection)
        self.message_content.setEnabled(has_single_selection)
        self.new_message_button.setEnabled(has_single_selection and self.__has_valid_author_user_id())
        self.edit_message_button.setEnabled(False)
        self.remove_message_button.setEnabled(False)
        self.threads_tree.clear()
        self.messages_list.clear()
        self.message_title.clear()
        self._show_message_details(None)
        self.message_content.clear()
        if has_single_selection:
            self.__messaging_controller.get_messages_by_topic(
                self._session_id, self.topics_list.selectedItems()[0].data(Qt.ItemDataRole.UserRole))

    @pyqtSlot()
    def messages_changed(self):
        current_thread_item = self.threads_tree.currentItem()
        current_thread_name = current_thread_item.text(0) if current_thread_item else None

        self.threads_tree.clear()
        self.messages_list.clear()
        thread_messages = {}
        default_thread_name = self.topics_list.currentItem().text() \
            if self.topics_list.currentItem() else ""
        for message in self.session.messages_model.contents or []:
            thread_name = self._thread_name_for_message(message, default_thread_name)
            thread_messages.setdefault(thread_name, []).append(message)

        target_tree_item = None
        for thread_name, messages in thread_messages.items():
            item = QTreeWidgetItem([thread_name, str(len(messages))])
            item.setToolTip(0, thread_name)
            item.setTextAlignment(1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            item.setData(0, Qt.ItemDataRole.UserRole, messages)
            font = item.font(0)
            font.setBold(any(self._message_unread(message) for message in messages))
            item.setFont(0, font)
            self.threads_tree.addTopLevelItem(item)
            if current_thread_name is not None and thread_name == current_thread_name:
                target_tree_item = item

        if self.threads_tree.topLevelItemCount() > 0:
            if target_tree_item is None:
                target_tree_item = self.threads_tree.topLevelItem(0)
            self.threads_tree.setCurrentItem(target_tree_item)
        else:
            self._pending_delete_index = None
            self.message_title.clear()
            self._show_message_details(None)
            self.message_content.clear()
            self.remove_message_button.setEnabled(False)
            self.edit_message_button.setEnabled(False)

    @staticmethod
    def _thread_name_for_message(message, default_thread_name):
        thread = message.get("thread")
        if isinstance(thread, dict):
            return thread.get("name", default_thread_name)
        return message.get("threadName") or message.get("thread_name") \
            or thread or message.get("name") or default_thread_name

    @staticmethod
    def _thread_id_for_message(message):
        thread = message.get("thread")
        if isinstance(thread, dict) and thread.get("id") is not None:
            return thread.get("id")
        return message.get("threadId")

    @pyqtSlot()
    def thread_selection_changed(self):
        self.messages_list.clear()
        selected_items = self.threads_tree.selectedItems()
        if len(selected_items) != 1:
            self.message_title.clear()
            self._show_message_details(None)
            self.message_content.clear()
            self.remove_message_button.setEnabled(False)
            self.edit_message_button.setEnabled(False)
            return
        for message in selected_items[0].data(0, Qt.ItemDataRole.UserRole) or []:
            item = QListWidgetItem(message.get("title", ""))
            item.setToolTip(message.get("title", ""))
            item.setData(Qt.ItemDataRole.UserRole, message)
            self._set_unread_font(item, self._message_unread(message))
            self.messages_list.addItem(item)
        if self.messages_list.count() > 0:
            if self._pending_delete_index is not None:
                idx = self._pending_delete_index
                self._pending_delete_index = None
                if idx < self.messages_list.count():
                    target_row = idx
                elif idx - 1 >= 0:
                    target_row = idx - 1
                else:
                    target_row = -1
            else:
                target_row = 0

            if target_row >= 0 and target_row < self.messages_list.count():
                self.messages_list.setCurrentRow(target_row)
            else:
                self.messages_list.clearSelection()
                self.message_title.clear()
                self._show_message_details(None)
                self.message_content.clear()
                self.remove_message_button.setEnabled(False)
                self.edit_message_button.setEnabled(False)
        else:
            self._pending_delete_index = None
            self.message_title.clear()
            self._show_message_details(None)
            self.message_content.clear()
            self.remove_message_button.setEnabled(False)
            self.edit_message_button.setEnabled(False)

    @pyqtSlot()
    def message_selection_changed(self):
        selected_items = self.messages_list.selectedItems()
        has_selection = len(selected_items) == 1
        self.remove_message_button.setEnabled(has_selection)
        self.edit_message_button.setEnabled(has_selection)
        if not has_selection:
            self.message_title.clear()
            self._show_message_details(None)
            self.message_content.clear()
            return
        message = selected_items[0].data(Qt.ItemDataRole.UserRole)
        self.message_title.setText(message.get("title", ""))
        self.message_content.setPlainText(message.get("body", ""))
        self._show_message_details(message)
        self._mark_displayed_message_read()

    @staticmethod
    def _set_unread_font(item, unread):
        font = item.font()
        font.setBold(unread)
        item.setFont(font)

    def _topic_unread(self, topic_id):
        unread = self.session.messages_model.unread_by_topic
        return isinstance(unread, dict) and bool(unread.get(str(topic_id)))

    def _message_unread(self, message):
        unread = self.session.messages_model.unread_by_topic
        return isinstance(unread, dict) and any(
            message.get("id") in ids for ids in unread.values())

    @pyqtSlot()
    def unread_state_changed(self):
        self.read_status_label.clear()
        for index in range(self.topics_list.count()):
            item = self.topics_list.item(index)
            self._set_unread_font(item, self._topic_unread(item.data(Qt.ItemDataRole.UserRole)))
        for index in range(self.threads_tree.topLevelItemCount()):
            item = self.threads_tree.topLevelItem(index)
            font = item.font(0)
            font.setBold(any(self._message_unread(message)
                             for message in item.data(0, Qt.ItemDataRole.UserRole) or []))
            item.setFont(0, font)
        for index in range(self.messages_list.count()):
            item = self.messages_list.item(index)
            self._set_unread_font(item, self._message_unread(item.data(Qt.ItemDataRole.UserRole)))
        self._mark_displayed_message_read()

    def _mark_displayed_message_read(self):
        message = self._selected_message()
        if self.isVisible() and self.message_content.isVisible() and message is not None and \
                self._message_unread(message):
            self.__messaging_controller.mark_message_read(self._session_id, str(message["id"]))

    @pyqtSlot(str, str)
    def read_tracking_failed(self, session_id, error):
        if session_id == self._session_id:
            self.read_status_label.setText(
                "Read tracking: {}. Check server version and read-tracking permissions.".format(error))

    @pyqtSlot(str, str)
    def message_delete_failed(self, session_id, error):
        if session_id != self._session_id:
            return
        self._pending_delete_index = None
        if self.message_delete_error_dialog is not None:
            self.message_delete_error_dialog.close()
        dialog = QMessageBox(self)
        dialog.setWindowTitle("Message Removal Failed")
        dialog.setIcon(QMessageBox.Icon.Critical)
        dialog.setText("The message could not be removed.")
        dialog.setInformativeText(error)
        dialog.setStandardButtons(QMessageBox.StandardButton.Close)
        self.message_delete_error_dialog = dialog
        dialog.show()

    def showEvent(self, event):
        super().showEvent(event)
        self.__messaging_controller.get_unread_message_ids(self._session_id)
        self._mark_displayed_message_read()

    def _show_message_details(self, message):
        author_id = message.get("authorUserId") if isinstance(message, dict) else None
        self.reply_message_button.setEnabled(
            author_id is not None and self.__has_valid_author_user_id())
        author_name = ""
        if author_id is not None:
            author_name = self._usernames().get(str(author_id)) or "User " + str(author_id)
        self.post_avatar.setText(author_name[:1].upper())
        self.post_avatar.setVisible(bool(author_name))
        if message is None:
            self.post_position.setText("No post selected")
        else:
            self.post_position.setText(
                f"Post {self.messages_list.currentRow() + 1} of {self.messages_list.count()}")
        self.message_author.setText(author_name)
        self.message_author.setCursorPosition(0)
        self._show_recipients(message)
        self.message_private.setChecked(self._is_private(message))

    @staticmethod
    def _is_private(message) -> bool:
        if not isinstance(message, dict):
            return False
        # The server's MessageDto serializes the flag as "isPrivate"; accept "private" as well.
        return bool(message.get("isPrivate", message.get("private", False)))

    def _show_recipients(self, message):
        names = self._recipient_names(message)
        if names:
            text = ", ".join(names)
        elif isinstance(message, dict):
            text = "No recipients" if self._is_private(message) else "Everyone"
        else:
            text = ""
        self.message_recipients.setText(text)
        self.message_recipients.setCursorPosition(0)

    def _usernames(self) -> dict:
        users = self.session.users_model.contents
        return {str(user.get("id")): user.get("username")
                for user in users if isinstance(user, dict)} if isinstance(users, list) else {}

    def _recipient_names(self, message) -> list:
        if not isinstance(message, dict):
            return []
        usernames = self._usernames()
        author_id = message.get("authorUserId")
        names = []
        for recipient in message.get("recipients") or []:
            if not isinstance(recipient, dict) or recipient.get("userId") is None:
                continue
            user_id = str(recipient["userId"])
            if author_id is not None and user_id == str(author_id):
                continue
            names.append(usernames.get(user_id) or "User " + user_id)
        return names

    def _selected_message(self):
        selected_items = self.messages_list.selectedItems()
        return selected_items[0].data(Qt.ItemDataRole.UserRole) if len(selected_items) == 1 else None

    @pyqtSlot()
    def add_topic(self):
        self.__messaging_controller.add_topic(
            self._session_id, self.add_topic_dialog.name_input.text().strip())

    @pyqtSlot()
    def remove_topic(self):
        selected_items = self.topics_list.selectedItems()
        if len(selected_items) == 1:
            self.__messaging_controller.delete_topic(
                self._session_id, selected_items[0].data(Qt.ItemDataRole.UserRole))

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
                self._session_id, selected_items[0].data(Qt.ItemDataRole.UserRole),
                self.edit_topic_dialog.name_input.text().strip())

    @pyqtSlot()
    def add_message(self):
        self._send_message(self.message_title.text().strip(),
                            self.message_content.toPlainText().strip())

    @pyqtSlot()
    def open_new_message_dialog(self):
        self._editing_message_id = None
        self._editing_thread_id = None
        self.new_message_dialog.open_for_new(self.session.user_id)
        self.recipient_users_changed()

    @pyqtSlot()
    def open_reply_message_dialog(self):
        message = self._selected_message()
        if not self.reply_message_button.isEnabled():
            return
        self._editing_message_id = None
        self._editing_thread_id = self._thread_id_for_message(message)
        quoted_body = "\n".join(">>" + line for line in message.get("body", "").split("\n"))
        self.new_message_dialog.open_for_reply(
            message.get("title", ""), quoted_body, message["authorUserId"], self._is_private(message))
        self.recipient_users_changed()

    @pyqtSlot()
    def open_edit_message_dialog(self):
        selected_items = self.messages_list.selectedItems()
        if len(selected_items) == 1:
            message = selected_items[0].data(Qt.ItemDataRole.UserRole)
            self._editing_message_id = message.get("id")
            self._editing_thread_id = self._thread_id_for_message(message)
            recipient_ids = [
                recipient.get("userId")
                for recipient in message.get("recipients", [])
                if isinstance(recipient, dict) and recipient.get("userId") is not None
            ]
            self.new_message_dialog.open_for_edit(
                message.get("title", ""), message.get("body", ""),
                recipient_ids, self.session.user_id, self._is_private(message))
            self.recipient_users_changed()

    def refresh_recipient_users(self):
        self.__messaging_controller.get_all_users(self._session_id)

    @pyqtSlot()
    def recipient_users_changed(self):
        users = self.session.users_model.contents
        # Anything other than a list (e.g. None) means GET_ALL_USERS has not answered yet; keep the loading state.
        if isinstance(users, list):
            self.new_message_dialog.set_users(users)
        self._show_message_details(self._selected_message())

    @pyqtSlot()
    def send_new_message(self):
        if self._send_message(self.new_message_dialog.title_input.text().strip(),
                              self.new_message_dialog.body_input.toPlainText().strip(),
                              self._editing_message_id, self._editing_thread_id,
                              self.new_message_dialog.recipients(),
                              self.new_message_dialog.is_private()):
            self.new_message_dialog.save_succeeded()

    def _send_message(self, title: str, body: str, message_id=None, thread_id=None, recipient_ids=None,
                      is_private: bool = False):
        selected_items = self.topics_list.selectedItems()
        if len(selected_items) != 1 or not title or not body:
            return False

        if not self.__has_valid_author_user_id():
            self.__show_message_save_error(
                "This connection is anonymous. Add valid user credentials for this remote system and reconnect "
                "before posting messages.")
            return False

        topic_id = selected_items[0].data(Qt.ItemDataRole.UserRole)
        try:
            if message_id is not None:
                self.__messaging_controller.update_message(
                    self._session_id, topic_id, thread_id, message_id,
                    self.session.user_id, title, body, recipient_ids or [], is_private=is_private)
            else:
                self.__messaging_controller.add_message(
                    self._session_id, topic_id, self.session.user_id, title, body, recipient_ids or [],
                    is_private=is_private, thread_id=thread_id)
        except Exception as error:
            details = "{0}: {1}".format(type(error).__name__, error)
            self.__show_message_save_error(details)
            return False

        self._editing_message_id = None
        self._editing_thread_id = None
        return True

    def __has_valid_author_user_id(self):
        try:
            return int(self.session.user_id) > 0
        except (TypeError, ValueError):
            return False

    def __show_message_save_error(self, details):
        if self.message_save_error_dialog is not None:
            self.message_save_error_dialog.close()

        dialog = QMessageBox(self)
        dialog.setWindowTitle("Message Save Failed")
        dialog.setIcon(QMessageBox.Icon.Critical)
        dialog.setText("The message could not be saved.")
        dialog.setInformativeText(details)
        dialog.setStandardButtons(QMessageBox.StandardButton.Close)
        self.message_save_error_dialog = dialog
        dialog.show()

    @pyqtSlot()
    def remove_message(self):
        selected_topics = self.topics_list.selectedItems()
        selected_messages = self.messages_list.selectedItems()
        if len(selected_topics) == 1 and len(selected_messages) == 1:
            self._pending_delete_index = self.messages_list.currentRow()
            topic_id = selected_topics[0].data(Qt.ItemDataRole.UserRole)
            message = selected_messages[0].data(Qt.ItemDataRole.UserRole)
            message_id = message.get("id")
            self.__messaging_controller.delete_message(
                self._session_id, topic_id, str(message_id))

    @pyqtSlot()
    def delete_message(self):
        self.remove_message()
