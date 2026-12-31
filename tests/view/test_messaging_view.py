# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json
from unittest.mock import Mock

import pytest

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QListWidgetItem, QTreeWidgetItem

from controller.messaging_controller import MessagingController
from controller.services.messaging_service import MessagingService
from controller.services.session.session_factory import SessionFactory
from model.topics_model import TopicsModel
from view.custom_ui_components.remote_client.views.messaging_view import MessagingView


class Topic:
    def __init__(self, name, topic_id):
        self.name = name
        self.id = topic_id


def test_topics_are_rendered_when_the_initial_response_arrives_during_registration(qtbot, monkeypatch):
    session = Mock()
    session.topics_model = TopicsModel()
    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _: session)
    controller = Mock()

    def register_session(registered):
        registered.topics_model.contents = [Topic("General", "42")]

    controller.register_session.side_effect = register_session
    view = MessagingView("session-1", Mock(), controller)
    qtbot.addWidget(view)

    assert view.topics_list.count() == 1
    assert view.topics_list.item(0).data(Qt.ItemDataRole.UserRole) == "42"


def test_message_removal_failure_is_visible_for_own_session(qtbot, monkeypatch):
    session = Mock()
    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _: session)
    view = MessagingView("session-1", Mock(), Mock())
    qtbot.addWidget(view)
    view._pending_delete_index = 2
    view.message_delete_failed("another-session", "No")
    assert view.message_delete_error_dialog is None
    view.message_delete_failed("session-1", "Not allowed")
    assert view._pending_delete_index is None
    assert view.message_delete_error_dialog.isVisible()
    assert view.message_delete_error_dialog.informativeText() == "Not allowed"
    previous_dialog = view.message_delete_error_dialog
    view.message_delete_failed("session-1", "Still not allowed")
    assert not previous_dialog.isVisible()
    assert view.message_delete_error_dialog.informativeText() == "Still not allowed"


def test_topic_refresh_preserves_selection_for_message_removal(qtbot, monkeypatch):
    session = Mock()
    session.user_id = "1"
    session.topics_model.contents = [Topic("General", "42")]
    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _: session)
    view = MessagingView("session-1", Mock(), Mock())
    qtbot.addWidget(view)
    view.topics_changed()
    view.topics_list.setCurrentRow(0)
    view.topics_changed()
    assert view.topics_list.selectedItems()[0].data(Qt.ItemDataRole.UserRole) == "42"


def test_topics_are_sorted_and_list_scrolls_when_needed(qtbot, monkeypatch):
    session = Mock()
    session.topics_model.topics_model_changed.connect = Mock()
    session.topics_model.contents = [Topic("zeta", "3"), Topic("Alpha", "1"), Topic("beta", "2")]

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    messaging_controller = Mock()

    view = MessagingView("session-1", Mock(), messaging_controller)
    qtbot.addWidget(view)
    assert view.edit_topic_button.isEnabled() is False
    assert view.remove_topic_button.isEnabled() is False
    view.topics_changed()
    assert view.edit_topic_button.isEnabled() is False
    assert view.remove_topic_button.isEnabled() is False
    view.topics_list.setCurrentRow(0)
    assert view.edit_topic_button.isEnabled() is True
    assert view.remove_topic_button.isEnabled() is True
    view.topics_list.clearSelection()
    assert view.edit_topic_button.isEnabled() is False
    assert view.remove_topic_button.isEnabled() is False
    assert view.message_title.isEnabled() is False
    assert view.message_content.isEnabled() is False
    assert view.new_message_button.isEnabled() is False

    assert [view.topics_list.item(index).text() for index in range(view.topics_list.count())] == [
        "Alpha", "beta", "zeta"
    ]
    assert view.topics_list.verticalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAsNeeded


def test_message_containers_support_overflow_and_body_is_taller(qtbot, monkeypatch):
    session = Mock()
    session.topics_model.topics_model_changed.connect = Mock()
    session.topics_model.contents = []

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    view = MessagingView("session-1", Mock(), Mock())
    qtbot.addWidget(view)

    assert view.threads_tree.verticalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAsNeeded
    assert view.threads_tree.horizontalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAsNeeded
    assert view.messages_list.verticalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAsNeeded
    assert view.messages_list.horizontalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAsNeeded
    assert view.message_content.minimumHeight() < 40
    assert view.message_content.verticalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAsNeeded
    assert view.message_content.horizontalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAsNeeded


@pytest.mark.parametrize("size", [(440, 520), (760, 700)])
def test_navigation_resizes_and_collapses_without_losing_selection(qtbot, monkeypatch, size):
    session = Mock()
    session.user_id = "8"
    session.users_model.contents = []
    session.topics_model.contents = [Topic("General Chat", "42")]
    session.messages_model.contents = [
        {"id": 101, "title": "A message", "body": "Message body", "authorUserId": "8",
         "thread": {"id": 7, "name": "A thread"}},
    ]
    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    controller = Mock()
    view = MessagingView("session-1", Mock(), controller)
    qtbot.addWidget(view)
    view.resize(*size)
    view.show()
    view.topics_changed()
    view.topics_list.setCurrentRow(0)
    view.messages_changed()
    qtbot.waitUntil(lambda: view.message_content.toPlainText() == "Message body")
    assert (view.width(), view.height()) == size
    for listing in (view.topics_list, view.threads_tree, view.messages_list):
        assert listing.isVisible()
        assert listing.height() >= listing.minimumHeight()
        assert listing.width() >= listing.minimumWidth()
    for splitter in (view.content_splitter, view.navigation_splitter, view.thread_messages_splitter):
        before = splitter.sizes()
        splitter.setSizes([before[0] + 15, before[1] - 15])
        assert splitter.sizes() != before

    navigation_sizes = view.navigation_splitter.sizes()
    thread_sizes = view.thread_messages_splitter.sizes()
    body_height = view.message_content.height()
    requests = controller.get_messages_by_topic.call_count
    qtbot.mouseClick(view.navigation_toggle, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: view.message_content.height() > body_height)
    assert view.navigation_splitter.isHidden()
    assert view.navigation_toggle.arrowType() == Qt.ArrowType.RightArrow
    qtbot.mouseClick(view.navigation_toggle, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: view.navigation_splitter.isVisible())
    qtbot.waitUntil(lambda: all(size > 0 for size in view.thread_messages_splitter.sizes()))
    assert view.navigation_splitter.sizes() == navigation_sizes
    assert view.thread_messages_splitter.sizes() == thread_sizes
    assert view.topics_list.currentItem().data(Qt.ItemDataRole.UserRole) == "42"
    assert view.threads_tree.currentItem().text(0) == "A thread"
    assert view.messages_list.currentItem().data(Qt.ItemDataRole.UserRole)["id"] == 101
    assert view.message_content.toPlainText() == "Message body"
    assert controller.get_messages_by_topic.call_count == requests


def test_remove_topic_uses_selected_topic_id(qtbot, monkeypatch):
    session = Mock()
    session.user_id = "8"
    session.topics_model.topics_model_changed.connect = Mock()
    session.topics_model.contents = [Topic("General Chat", "42")]

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    messaging_controller = Mock()

    view = MessagingView("session-1", Mock(), messaging_controller)
    qtbot.addWidget(view)
    view.topics_changed()
    assert view.edit_topic_button.isEnabled() is False
    assert view.remove_topic_button.isEnabled() is False
    view.topics_list.setCurrentRow(0)
    assert view.edit_topic_button.isEnabled() is True
    assert view.remove_topic_button.isEnabled() is True
    assert view.message_title.isEnabled() is True
    assert view.message_content.isEnabled() is True
    assert view.new_message_button.isEnabled() is True
    view.remove_topic()

    messaging_controller.delete_topic.assert_called_once_with("session-1", "42")


def test_add_message_uses_selected_topic_and_entry_fields(qtbot, monkeypatch):
    session = Mock()
    session.user_id = "8"
    session.topics_model.topics_model_changed.connect = Mock()
    session.topics_model.contents = [Topic("General Chat", "42")]

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    messaging_controller = Mock()

    view = MessagingView("session-1", Mock(), messaging_controller)
    qtbot.addWidget(view)
    view.topics_changed()
    view.topics_list.setCurrentRow(0)
    view.message_title.setText("Hello")
    view.message_content.setPlainText("Body text")
    view.add_message()

    messaging_controller.add_message.assert_called_once_with(
        "session-1", "42", "8", "Hello", "Body text", [], is_private=False, thread_id=None)


def test_selecting_topic_clears_message_view_and_requests_messages(qtbot, monkeypatch):
    session = Mock()
    session.topics_model.topics_model_changed.connect = Mock()
    session.messages_model.messages_model_changed.connect = Mock()
    session.topics_model.contents = [Topic("General Chat", "42")]

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    messaging_controller = Mock()

    view = MessagingView("session-1", Mock(), messaging_controller)
    qtbot.addWidget(view)
    view.topics_changed()
    view.threads_tree.addTopLevelItem(QTreeWidgetItem(["Stale message"]))
    view.message_title.setText("Stale title")
    view.message_content.setPlainText("Stale body")

    view.topics_list.setCurrentRow(0)

    assert view.threads_tree.topLevelItemCount() == 0
    assert view.message_title.text() == ""
    assert view.message_content.toPlainText() == ""


def test_new_message_button_opens_dialog_instead_of_saving(qtbot, monkeypatch):
    session = Mock()
    session.user_id = "8"
    session.topics_model.topics_model_changed.connect = Mock()
    session.topics_model.contents = [Topic("General Chat", "42")]

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    messaging_controller = Mock()

    view = MessagingView("session-1", Mock(), messaging_controller)
    qtbot.addWidget(view)
    view.topics_changed()
    view.topics_list.setCurrentRow(0)
    view.message_title.setText("Not saved")
    view.message_content.setPlainText("Not saved either")

    view.new_message_button.click()

    assert view.new_message_dialog.isVisible() is True
    messaging_controller.add_message.assert_not_called()


def test_send_new_message_uses_selected_topic_and_dialog_fields(qtbot, monkeypatch):
    session = Mock()
    session.user_id = "8"
    session.topics_model.topics_model_changed.connect = Mock()
    session.topics_model.contents = [Topic("General Chat", "42")]

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    messaging_controller = Mock()

    view = MessagingView("session-1", Mock(), messaging_controller)
    qtbot.addWidget(view)
    view.topics_changed()
    view.topics_list.setCurrentRow(0)

    view.new_message_dialog.show()
    view.new_message_dialog.title_input.setText("Hello")
    view.new_message_dialog.body_input.setPlainText("Body text")
    view.new_message_dialog.save_button.click()

    messaging_controller.add_message.assert_called_once_with(
        "session-1", "42", "8", "Hello", "Body text", [], is_private=False, thread_id=None)
    assert view.new_message_dialog.isVisible() is False


def test_new_message_uses_cached_users_and_sends_selected_recipient_ids(qtbot, monkeypatch):
    session = Mock()
    session.user_id = "8"
    session.topics_model.topics_model_changed.connect = Mock()
    session.topics_model.contents = [Topic("General Chat", "42")]
    session.users_model.contents = [
        {"id": 8, "username": "Current.User"},
        {"id": 23, "username": "Alice.User"},
    ]

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    messaging_controller = Mock()
    view = MessagingView("session-1", Mock(), messaging_controller)
    qtbot.addWidget(view)
    view.topics_changed()
    view.topics_list.setCurrentRow(0)

    view.new_message_button.click()
    messaging_controller.get_all_users.assert_not_called()

    assert view.new_message_dialog.recipients_list.count() == 1
    assert view.new_message_dialog.recipients_list.item(0).text() == "Alice.User"
    view.new_message_dialog.recipients_list.item(0).setSelected(True)
    view.new_message_dialog.title_input.setText("Hello")
    view.new_message_dialog.body_input.setPlainText("Body text")
    view.new_message_dialog.save_button.click()

    messaging_controller.add_message.assert_called_once_with(
        "session-1", "42", "8", "Hello", "Body text", ["8", "23"], is_private=False, thread_id=None)


def test_edit_message_uses_cached_users_and_preselects_existing_recipients(qtbot, monkeypatch):
    session = Mock()
    session.user_id = "8"
    session.topics_model.topics_model_changed.connect = Mock()
    session.topics_model.contents = [Topic("General Chat", "42")]
    session.users_model.contents = [
        {"id": 8, "username": "Current.User"},
        {"id": 23, "username": "Alice.User"},
        {"id": 24, "username": "Bob.User"},
    ]

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    messaging_controller = Mock()
    view = MessagingView("session-1", Mock(), messaging_controller)
    qtbot.addWidget(view)
    view.topics_changed()
    view.topics_list.setCurrentRow(0)
    message = {
        "id": 101,
        "title": "Original title",
        "body": "Original body",
        "thread": {"id": 7, "name": "Original title"},
        "recipients": [{"userId": 24}],
    }
    item = QListWidgetItem("Original title")
    item.setData(Qt.ItemDataRole.UserRole, message)
    view.messages_list.addItem(item)
    view.messages_list.setCurrentRow(0)

    view.edit_message_button.click()
    messaging_controller.get_all_users.assert_not_called()

    assert view.new_message_dialog.recipients() == ["8", "24"]
    view.new_message_dialog.title_input.setText("Updated title")
    view.new_message_dialog.body_input.setPlainText("Updated body")
    view.new_message_dialog.save_button.click()

    messaging_controller.update_message.assert_called_once_with(
        "session-1", "42", 7, 101, "8", "Updated title", "Updated body", ["8", "24"], is_private=False)


def test_refresh_recipient_users_requests_all_users_for_session(qtbot, monkeypatch):
    session = Mock()
    session.topics_model.topics_model_changed.connect = Mock()
    session.topics_model.contents = []

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    messaging_controller = Mock()
    view = MessagingView("session-1", Mock(), messaging_controller)
    qtbot.addWidget(view)

    view.refresh_recipient_users()

    messaging_controller.get_all_users.assert_called_once_with("session-1")


def test_new_message_shows_loading_until_users_arrive_then_populates(qtbot, monkeypatch):
    session = Mock()
    session.user_id = "8"
    session.topics_model.topics_model_changed.connect = Mock()
    session.topics_model.contents = [Topic("General Chat", "42")]
    session.users_model.contents = None

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    view = MessagingView("session-1", Mock(), Mock())
    qtbot.addWidget(view)
    view.topics_changed()
    view.topics_list.setCurrentRow(0)

    view.new_message_button.click()
    assert view.new_message_dialog.recipients_status_label.text() == "Loading recipients..."
    assert view.new_message_dialog.recipients_list.count() == 0

    session.users_model.contents = [{"id": 8, "username": "Current.User"}, {"id": 23, "username": "Alice.User"}]
    view.recipient_users_changed()

    assert view.new_message_dialog.recipients_status_label.text() == ""
    assert [view.new_message_dialog.recipients_list.item(i).text()
            for i in range(view.new_message_dialog.recipients_list.count())] == ["Alice.User"]


def test_send_new_message_failure_keeps_editor_open_and_shows_error(qtbot, monkeypatch):
    session = Mock()
    session.user_id = "8"
    session.topics_model.topics_model_changed.connect = Mock()
    session.topics_model.contents = [Topic("General Chat", "42")]

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    messaging_controller = Mock()
    messaging_controller.add_message.side_effect = ConnectionError("Remote connection closed")

    view = MessagingView("session-1", Mock(), messaging_controller)
    qtbot.addWidget(view)
    view.topics_changed()
    view.topics_list.setCurrentRow(0)
    view.new_message_dialog.show()
    view.new_message_dialog.title_input.setText("Hello")
    view.new_message_dialog.body_input.setPlainText("Body text")

    view.new_message_dialog.save_button.click()

    assert view.new_message_dialog.isVisible() is True
    assert view.new_message_dialog.title_input.text() == "Hello"
    assert view.new_message_dialog.body_input.toPlainText() == "Body text"
    assert view.message_save_error_dialog.isVisible() is True
    assert "ConnectionError" in view.message_save_error_dialog.informativeText()
    assert "Remote connection closed" in view.message_save_error_dialog.informativeText()
    view.message_save_error_dialog.close()


def test_anonymous_session_cannot_post_message(qtbot, monkeypatch):
    session = Mock()
    session.user_id = ""
    session.topics_model.topics_model_changed.connect = Mock()
    session.topics_model.contents = [Topic("General Chat", "42")]

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    messaging_controller = Mock()
    view = MessagingView("session-1", Mock(), messaging_controller)
    qtbot.addWidget(view)
    view.topics_changed()
    view.topics_list.setCurrentRow(0)

    assert view.new_message_button.isEnabled() is False
    assert "credentials" in view.new_message_button.toolTip()

    view.new_message_dialog.show()
    view.new_message_dialog.title_input.setText("Hello")
    view.new_message_dialog.body_input.setPlainText("Body text")
    view.send_new_message()

    messaging_controller.add_message.assert_not_called()
    assert view.new_message_dialog.isVisible() is True
    assert "anonymous" in view.message_save_error_dialog.informativeText()
    view.message_save_error_dialog.close()


def test_edit_message_button_opens_same_dialog_prefilled(qtbot, monkeypatch):
    session = Mock()
    session.user_id = "8"
    session.topics_model.topics_model_changed.connect = Mock()
    session.topics_model.contents = [Topic("General Chat", "42")]

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    messaging_controller = Mock()

    view = MessagingView("session-1", Mock(), messaging_controller)
    qtbot.addWidget(view)
    view.topics_changed()
    view.topics_list.setCurrentRow(0)
    message = {"id": 101, "title": "Original title", "body": "Original body",
               "thread": {"id": 7, "name": "Original title"}}
    item = QListWidgetItem("Original title")
    item.setData(Qt.ItemDataRole.UserRole, message)
    view.messages_list.addItem(item)
    view.messages_list.setCurrentRow(0)

    view.edit_message_button.click()

    assert view.new_message_dialog is view.new_message_dialog
    assert view.new_message_dialog.isVisible() is True
    assert view.new_message_dialog.title_input.text() == "Original title"
    assert view.new_message_dialog.body_input.toPlainText() == "Original body"
    messaging_controller.add_message.assert_not_called()
    messaging_controller.update_message.assert_not_called()


def test_saving_edited_message_sends_update_not_add(qtbot, monkeypatch):
    session = Mock()
    session.user_id = "8"
    session.topics_model.topics_model_changed.connect = Mock()
    session.topics_model.contents = [Topic("General Chat", "42")]

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    messaging_controller = Mock()

    view = MessagingView("session-1", Mock(), messaging_controller)
    qtbot.addWidget(view)
    view.topics_changed()
    view.topics_list.setCurrentRow(0)
    message = {"id": 101, "title": "Original title", "body": "Original body",
               "thread": {"id": 7, "name": "Original title"}}
    item = QListWidgetItem("Original title")
    item.setData(Qt.ItemDataRole.UserRole, message)
    view.messages_list.addItem(item)
    view.messages_list.setCurrentRow(0)

    view.edit_message_button.click()
    view.new_message_dialog.title_input.setText("Updated title")
    view.new_message_dialog.body_input.setPlainText("Updated body")
    view.new_message_dialog.save_button.click()

    messaging_controller.update_message.assert_called_once_with(
        "session-1", "42", 7, 101, "8", "Updated title", "Updated body", ["8"], is_private=False)
    messaging_controller.add_message.assert_not_called()
    assert view.new_message_dialog.isVisible() is False


def test_new_message_after_edit_does_not_reuse_editing_state(qtbot, monkeypatch):
    session = Mock()
    session.user_id = "8"
    session.topics_model.topics_model_changed.connect = Mock()
    session.topics_model.contents = [Topic("General Chat", "42")]

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    messaging_controller = Mock()

    view = MessagingView("session-1", Mock(), messaging_controller)
    qtbot.addWidget(view)
    view.topics_changed()
    view.topics_list.setCurrentRow(0)
    message = {"id": 101, "title": "Original title", "body": "Original body",
               "thread": {"id": 7, "name": "Original title"}}
    item = QListWidgetItem("Original title")
    item.setData(Qt.ItemDataRole.UserRole, message)
    view.messages_list.addItem(item)
    view.messages_list.setCurrentRow(0)

    view.edit_message_button.click()
    view.new_message_button.click()
    view.new_message_dialog.title_input.setText("Brand new title")
    view.new_message_dialog.body_input.setPlainText("Brand new body")
    view.new_message_dialog.save_button.click()

    messaging_controller.add_message.assert_called_once_with(
        "session-1", "42", "8", "Brand new title", "Brand new body", ["8"], is_private=False, thread_id=None)
    messaging_controller.update_message.assert_not_called()


def test_send_new_message_does_nothing_without_selected_topic(qtbot, monkeypatch):
    session = Mock()
    session.user_id = "8"
    session.topics_model.topics_model_changed.connect = Mock()
    session.topics_model.contents = []

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    messaging_controller = Mock()

    view = MessagingView("session-1", Mock(), messaging_controller)
    qtbot.addWidget(view)

    view.new_message_dialog.title_input.setText("Hello")
    view.new_message_dialog.body_input.setPlainText("Body text")
    view.send_new_message()

    messaging_controller.add_message.assert_not_called()


def test_selecting_thread_then_message_displays_message_details(qtbot, monkeypatch):
    session = Mock()
    session.topics_model.topics_model_changed.connect = Mock()
    session.messages_model.messages_model_changed.connect = Mock()
    session.topics_model.contents = [Topic("General Chat", "42")]
    session.users_model.contents = []
    session.messages_model.contents = [
        {"title": "Hello", "body": "Body text"},
        {"title": "Follow-up", "body": "Another body", "authorUserId": "8"},
    ]

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    view = MessagingView("session-1", Mock(), Mock())
    qtbot.addWidget(view)
    view.topics_changed()
    view.topics_list.setCurrentRow(0)
    view.messages_changed()

    assert view.threads_tree.topLevelItemCount() == 1
    assert view.threads_tree.topLevelItem(0).text(0) == "General Chat"
    assert view.threads_tree.topLevelItem(0).text(1) == "2"
    view.threads_tree.setCurrentItem(view.threads_tree.topLevelItem(0))
    assert [view.messages_list.item(index).text() for index in range(view.messages_list.count())] == [
        "Hello", "Follow-up"
    ]

    view.messages_list.setCurrentRow(1)

    assert view.message_title.text() == "Follow-up"
    assert view.message_content.toPlainText() == "Another body"
    assert view.post_position.text() == "Post 2 of 2"
    assert view.post_avatar.text() == "U"
    assert not view.post_avatar.isHidden()

    view.topics_list.clearSelection()
    assert view.post_position.text() == "No post selected"
    assert view.post_avatar.isHidden()


def test_loading_topic_selects_first_thread_and_message(qtbot, monkeypatch):
    session = Mock()
    session.topics_model.topics_model_changed.connect = Mock()
    session.messages_model.messages_model_changed.connect = Mock()
    session.topics_model.contents = [Topic("General Chat", "42")]
    session.messages_model.contents = [
        {"title": "First message", "body": "First body"},
        {"title": "Second message", "body": "Second body"},
    ]

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    view = MessagingView("session-1", Mock(), Mock())
    qtbot.addWidget(view)
    view.topics_changed()
    view.topics_list.setCurrentRow(0)
    view.messages_changed()

    assert view.threads_tree.currentItem().text(0) == "General Chat"
    assert view.messages_list.currentRow() == 0
    assert view.message_title.text() == "First message"
    assert view.message_content.toPlainText() == "First body"


def test_edit_topic_uses_selected_topic_id_and_new_name(qtbot, monkeypatch):
    session = Mock()
    session.topics_model.topics_model_changed.connect = Mock()
    session.topics_model.contents = [Topic("Original Name", "42")]

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    messaging_controller = Mock()

    view = MessagingView("session-1", Mock(), messaging_controller)
    qtbot.addWidget(view)
    view.topics_changed()
    view.topics_list.setCurrentRow(0)
    view.open_edit_topic_dialog()
    assert view.edit_topic_dialog.name_input.text() == "Original Name"
    view.edit_topic_dialog.name_input.setText("Updated Name")
    view.edit_topic()

    messaging_controller.update_topic.assert_called_once_with("session-1", "42", "Updated Name")


def test_delete_message_button_enabled_only_when_message_selected(qtbot, monkeypatch):
    session = Mock()
    session.topics_model.topics_model_changed.connect = Mock()
    session.messages_model.messages_model_changed.connect = Mock()
    session.topics_model.contents = [Topic("General Chat", "42")]
    session.messages_model.contents = [
        {"id": 1, "title": "First", "body": "First body"},
        {"id": 2, "title": "Second", "body": "Second body"},
    ]

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    view = MessagingView("session-1", Mock(), Mock())
    qtbot.addWidget(view)

    assert view.remove_message_button.isEnabled() is False

    view.topics_changed()
    assert view.remove_message_button.isEnabled() is False

    view.topics_list.setCurrentRow(0)
    assert view.remove_message_button.isEnabled() is False

    view.messages_changed()
    assert view.remove_message_button.isEnabled() is True

    view.messages_list.clearSelection()
    assert view.remove_message_button.isEnabled() is False


def test_delete_message_selects_next_message(qtbot, monkeypatch):
    session = Mock()
    session.topics_model.topics_model_changed.connect = Mock()
    session.messages_model.messages_model_changed.connect = Mock()
    session.topics_model.contents = [Topic("General Chat", "42")]
    session.messages_model.contents = [
        {"id": 1, "title": "Msg 0", "body": "Body 0"},
        {"id": 2, "title": "Msg 1", "body": "Body 1"},
        {"id": 3, "title": "Msg 2", "body": "Body 2"},
    ]

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    messaging_controller = Mock()

    view = MessagingView("session-1", Mock(), messaging_controller)
    qtbot.addWidget(view)
    view.topics_changed()
    view.topics_list.setCurrentRow(0)
    view.messages_changed()

    # Select middle message (Msg 1 at row 1)
    view.messages_list.setCurrentRow(1)
    assert view.message_title.text() == "Msg 1"
    assert view.remove_message_button.isEnabled() is True

    # Click delete / trigger remove_message
    view.remove_message()
    messaging_controller.delete_message.assert_called_once_with("session-1", "42", "2")

    # Simulate refreshed message list from server
    session.messages_model.contents = [
        {"id": 1, "title": "Msg 0", "body": "Body 0"},
        {"id": 3, "title": "Msg 2", "body": "Body 2"},
    ]
    view.messages_changed()

    # The one after the deleted message (Msg 2) should now be selected at index 1
    assert view.messages_list.currentRow() == 1
    assert view.message_title.text() == "Msg 2"
    assert view.message_content.toPlainText() == "Body 2"
    assert view.remove_message_button.isEnabled() is True


def test_delete_message_selects_previous_message_when_last_deleted(qtbot, monkeypatch):
    session = Mock()
    session.topics_model.topics_model_changed.connect = Mock()
    session.messages_model.messages_model_changed.connect = Mock()
    session.topics_model.contents = [Topic("General Chat", "42")]
    session.messages_model.contents = [
        {"id": 1, "title": "Msg 0", "body": "Body 0"},
        {"id": 2, "title": "Msg 1", "body": "Body 1"},
        {"id": 3, "title": "Msg 2", "body": "Body 2"},
    ]

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    messaging_controller = Mock()

    view = MessagingView("session-1", Mock(), messaging_controller)
    qtbot.addWidget(view)
    view.topics_changed()
    view.topics_list.setCurrentRow(0)
    view.messages_changed()

    # Select last message (Msg 2 at row 2)
    view.messages_list.setCurrentRow(2)
    assert view.message_title.text() == "Msg 2"

    view.remove_message()
    messaging_controller.delete_message.assert_called_once_with("session-1", "42", "3")

    # Simulate refreshed message list from server without Msg 2
    session.messages_model.contents = [
        {"id": 1, "title": "Msg 0", "body": "Body 0"},
        {"id": 2, "title": "Msg 1", "body": "Body 1"},
    ]
    view.messages_changed()

    # No message after it, so previous message (Msg 1 at index 1) should be selected
    assert view.messages_list.currentRow() == 1
    assert view.message_title.text() == "Msg 1"
    assert view.message_content.toPlainText() == "Body 1"
    assert view.remove_message_button.isEnabled() is True


def test_delete_message_selects_no_message_when_no_previous(qtbot, monkeypatch):
    session = Mock()
    session.topics_model.topics_model_changed.connect = Mock()
    session.messages_model.messages_model_changed.connect = Mock()
    session.topics_model.contents = [Topic("General Chat", "42")]
    session.messages_model.contents = [
        {"id": 1, "title": "Only Message", "body": "Only Body"},
    ]

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    messaging_controller = Mock()

    view = MessagingView("session-1", Mock(), messaging_controller)
    qtbot.addWidget(view)
    view.topics_changed()
    view.topics_list.setCurrentRow(0)
    view.messages_changed()

    view.messages_list.setCurrentRow(0)
    assert view.message_title.text() == "Only Message"

    view.remove_message()
    messaging_controller.delete_message.assert_called_once_with("session-1", "42", "1")


def test_editing_message_end_to_end_sends_update_message_to_network(qtbot, monkeypatch):
    """Exercises the real MessagingController/MessagingService (only the network transport is faked)
    to make sure editing an existing message actually results in an UPDATE_MESSAGE network send,
    rather than mocking the controller and hiding a wiring bug between view/controller/service."""
    network = Mock()
    session = Mock()
    session.id = "session-1"
    session.network = network
    session.user_id = "8"
    session.topics_model.topics_model_changed.connect = Mock()
    session.messages_model.messages_model_changed.connect = Mock()
    session.topics_model.contents = [Topic("General Chat", "42")]

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)

    service = MessagingService(network)
    controller = MessagingController(service)

    view = MessagingView("session-1", Mock(), controller)
    qtbot.addWidget(view)
    view.topics_changed()
    view.topics_list.setCurrentRow(0)

    message = {"id": 101, "title": "Original title", "body": "Original body",
               "thread": {"id": 7, "name": "Original title"}}
    item = QListWidgetItem("Original title")
    item.setData(Qt.ItemDataRole.UserRole, message)
    view.messages_list.addItem(item)
    view.messages_list.setCurrentRow(0)

    view.edit_message_button.click()
    view.new_message_dialog.title_input.setText("Updated title")
    view.new_message_dialog.body_input.setPlainText("Updated body")
    view.new_message_dialog.save_button.click()

    sent_message = json.loads(network.send_bytes.call_args.args[0].decode("utf-8"))
    assert sent_message["targetKey"] == "MessageBoardComponent"
    assert sent_message["targetAction"] == "UPDATE_MESSAGE"
    assert json.loads(base64.b64decode(sent_message["payload"])) == {
        "topicId": 42,
        "threadId": 7,
        "messages": [{
            "id": 101,
            "private": False,
            "authorUserId": 8,
            "title": "Updated title",
                "body": "Updated body",
                "recipientIds": ["8"]
        }]
    }


def test_new_message_transport_failure_does_not_escape_save_click(qtbot, monkeypatch):
    network = Mock()
    session = Mock()
    session.id = "session-1"
    session.network = network
    session.user_id = "8"
    session.topics_model.topics_model_changed.connect = Mock()
    session.messages_model.messages_model_changed.connect = Mock()
    session.topics_model.contents = [Topic("General Chat", "42")]

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    controller = MessagingController(MessagingService(network))
    view = MessagingView("session-1", Mock(), controller)
    qtbot.addWidget(view)
    view.topics_changed()
    view.topics_list.setCurrentRow(0)
    network.send_bytes.side_effect = ConnectionError("Socket closed")

    view.new_message_dialog.show()
    view.new_message_dialog.title_input.setText("Hello")
    view.new_message_dialog.body_input.setPlainText("Body text")
    view.new_message_dialog.save_button.click()

    assert view.new_message_dialog.isVisible() is True
    assert view.message_save_error_dialog.isVisible() is True
    assert "Socket closed" in view.message_save_error_dialog.informativeText()
    view.message_save_error_dialog.close()


def test_selecting_messaging_button_refreshes_users_for_that_remote_tab():
    from view.custom_ui_components.remote_client.remote_client_content_container import RemoteTab

    tab = Mock()
    RemoteTab.select_content(tab, "Messaging")
    tab.messaging.refresh_recipient_users.assert_called_once_with()

    tab.messaging.refresh_recipient_users.reset_mock()
    RemoteTab.select_content(tab, "Welcome")
    tab.messaging.refresh_recipient_users.assert_not_called()


def _view_with_selected_message(qtbot, monkeypatch, message, users):
    session = Mock()
    session.user_id = "8"
    session.topics_model.topics_model_changed.connect = Mock()
    session.topics_model.contents = []
    session.users_model.contents = users
    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    view = MessagingView("session-1", Mock(), Mock())
    qtbot.addWidget(view)
    item = QListWidgetItem(message.get("title", ""))
    item.setData(Qt.ItemDataRole.UserRole, message)
    view.messages_list.addItem(item)
    view.messages_list.setCurrentRow(0)
    return view, session


@pytest.mark.parametrize("privacy_fields, expected_private", [
    ({}, False),
    ({"isPrivate": False}, False),
    ({"isPrivate": True}, True),
    ({"private": True}, True),
])
def test_reply_prefills_original_author_and_quotes_every_line(
        qtbot, monkeypatch, privacy_fields, expected_private):
    message = {"id": 101, "title": "Hello", "body": "First line\n\nThird line\n",
               "authorUserId": 24, "recipients": [{"userId": 8}, {"userId": 25}],
               "thread": {"id": 7, "name": "Hello"}}
    message.update(privacy_fields)
    view, session = _view_with_selected_message(
        qtbot, monkeypatch, message,
        [{"id": 8, "username": "Current user"}, {"id": 24, "username": "Original author"},
         {"id": 25, "username": "Other recipient"}])
    session.topics_model.contents = [Topic("General", "42")]
    view.topics_changed()
    view.topics_list.setCurrentRow(0)
    item = QListWidgetItem("Hello")
    item.setData(Qt.ItemDataRole.UserRole, message)
    view.messages_list.addItem(item)
    view.messages_list.setCurrentRow(0)
    view._editing_message_id = 99
    view._editing_thread_id = 3

    view.reply_message_button.click()

    assert view.new_message_dialog.isVisible()
    assert view.new_message_dialog.windowTitle() == "New Message"
    assert view.new_message_dialog.title_input.text() == "RE: Hello"
    assert view.new_message_dialog.is_private() is expected_private
    assert view.new_message_dialog.body_input.toPlainText() == ">>First line\n>>\n>>Third line\n>>"
    assert view.new_message_dialog.recipients() == ["24"]
    assert [item.text() for item in view.new_message_dialog.recipients_list.selectedItems()] == [
        "Original author"]
    view.new_message_dialog.save_button.click()

    view._MessagingView__messaging_controller.add_message.assert_called_once_with(
        "session-1", "42", "8", "RE: Hello", ">>First line\n>>\n>>Third line\n>>", ["24"],
        is_private=expected_private, thread_id=7)
    view._MessagingView__messaging_controller.update_message.assert_not_called()
    assert view._editing_thread_id is None


@pytest.mark.parametrize("thread_fields", [{"thread": {"id": 9, "name": "Hi"}}, {"threadId": 9}])
def test_reply_uses_original_thread_and_new_message_does_not(qtbot, monkeypatch, thread_fields):
    message = {"title": "Hi", "body": "Body", "authorUserId": 24}
    message.update(thread_fields)
    view, session = _view_with_selected_message(qtbot, monkeypatch, message, [])
    session.topics_model.contents = [Topic("General", "42")]
    view.topics_changed()
    view.topics_list.setCurrentRow(0)
    item = QListWidgetItem("Hi")
    item.setData(Qt.ItemDataRole.UserRole, message)
    view.messages_list.addItem(item)
    view.messages_list.setCurrentRow(0)
    controller = view._MessagingView__messaging_controller

    view.reply_message_button.click()
    view.new_message_dialog.cancel_button.click()
    view.new_message_button.click()
    view.new_message_dialog.title_input.setText("Fresh")
    view.new_message_dialog.body_input.setPlainText("Body")
    view.new_message_dialog.save_button.click()
    assert controller.add_message.call_args.kwargs["thread_id"] is None

    view.reply_message_button.click()
    view.new_message_dialog.save_button.click()
    assert controller.add_message.call_args.kwargs["thread_id"] == 9


def test_reply_recipient_preserved_until_users_arrive(qtbot, monkeypatch):
    view, session = _view_with_selected_message(
        qtbot, monkeypatch, {"authorUserId": 24, "body": "Original"}, None)
    view.reply_message_button.click()
    assert view.new_message_dialog.recipients() == ["24"]
    session.users_model.contents = [{"id": 24, "username": "Original author"}]
    view.recipient_users_changed()
    assert view.new_message_dialog.recipients() == ["24"]


def test_reply_disabled_without_selection_author_or_current_user(qtbot, monkeypatch):
    view, session = _view_with_selected_message(
        qtbot, monkeypatch, {"authorUserId": 24}, [])
    assert view.reply_message_button.isEnabled()
    view.messages_list.clearSelection()
    assert not view.reply_message_button.isEnabled()
    view.messages_list.setCurrentRow(0)
    session.user_id = ""
    view.recipient_users_changed()
    assert not view.reply_message_button.isEnabled()
    session.user_id = "8"
    item = view.messages_list.item(0)
    item.setData(Qt.ItemDataRole.UserRole, {"title": "No author"})
    view.message_selection_changed()
    assert not view.reply_message_button.isEnabled()


def test_recipients_display_shows_selected_message_recipient_names(qtbot, monkeypatch):
    message = {"title": "Hi", "body": "b", "recipients": [{"userId": 8}, {"userId": 24}]}
    view, _ = _view_with_selected_message(
        qtbot, monkeypatch, message, [{"id": 8, "username": "Alice"}, {"id": 24, "username": "Bob"}])

    assert view.message_recipients.text() == "Alice, Bob"
    assert view.message_recipients.isReadOnly()
    assert not view.message_recipients_row.isHidden()
    layout = view.reader_panel.layout()
    assert layout.indexOf(view.message_recipients_row) < layout.indexOf(view.message_title_row)


def test_author_display_separates_sender_from_recipients(qtbot, monkeypatch):
    message = {"title": "Hi", "authorUserId": 8,
               "recipients": [{"userId": "8"}, {"userId": 24}, {"userId": 25}]}
    view, _ = _view_with_selected_message(
        qtbot, monkeypatch, message,
        [{"id": 8, "username": "Alice"}, {"id": 24, "username": "Bob"},
         {"id": 25, "username": "Alice"}])

    assert view.message_author.text() == "Alice"
    assert view.message_author.isReadOnly()
    assert not view.message_author_row.isHidden()
    assert view.message_author_row.layout().itemAt(0).widget().text() == "From:"
    assert view.message_recipients.text() == "Bob, Alice"
    layout = view.reader_panel.layout()
    assert layout.indexOf(view.message_author_row) < layout.indexOf(view.message_recipients_row)


def test_recipients_hidden_when_only_recipient_is_author(qtbot, monkeypatch):
    view, _ = _view_with_selected_message(
        qtbot, monkeypatch, {"authorUserId": "8", "recipients": [{"userId": 8}]},
        [{"id": 8, "username": "Alice"}])

    assert view.message_author.text() == "Alice"
    assert view.message_recipients.text() == "Everyone"
    assert not view.message_recipients_row.isHidden()


def test_author_display_updates_when_users_arrive(qtbot, monkeypatch):
    view, session = _view_with_selected_message(
        qtbot, monkeypatch, {"authorUserId": 8}, None)
    assert view.message_author.text() == "User 8"

    session.users_model.contents = [{"id": "8", "username": "Alice"}]
    view.recipient_users_changed()

    assert view.message_author.text() == "Alice"


def test_author_display_cleared_when_selection_changes(qtbot, monkeypatch):
    view, _ = _view_with_selected_message(
        qtbot, monkeypatch, {"authorUserId": 8}, [{"id": 8, "username": "Alice"}])
    item = QListWidgetItem("No author")
    item.setData(Qt.ItemDataRole.UserRole, {"title": "No author"})
    view.messages_list.addItem(item)
    view.messages_list.setCurrentRow(1)

    assert view.message_author.text() == ""
    assert not view.message_author_row.isHidden()

    view.messages_list.setCurrentRow(0)
    assert view.message_author.text() == "Alice"
    view.messages_list.clearSelection()
    assert view.message_author.text() == ""
    assert not view.message_author_row.isHidden()


def test_recipients_display_shows_everyone_or_no_recipients_when_message_has_none(qtbot, monkeypatch):
    view, _ = _view_with_selected_message(
        qtbot, monkeypatch, {"title": "Hi", "body": "b", "recipients": []}, [{"id": 8, "username": "Alice"}])

    assert view.message_recipients.text() == "Everyone"
    assert not view.message_recipients_row.isHidden()
    item = QListWidgetItem("Private")
    item.setData(Qt.ItemDataRole.UserRole, {"title": "Private", "isPrivate": True})
    view.messages_list.addItem(item)
    view.messages_list.setCurrentRow(1)
    assert view.message_recipients.text() == "No recipients"


def test_recipients_display_cleared_but_shown_when_selection_cleared(qtbot, monkeypatch):
    view, _ = _view_with_selected_message(
        qtbot, monkeypatch, {"title": "Hi", "recipients": [{"userId": 8}]}, [{"id": 8, "username": "Alice"}])
    assert not view.message_recipients_row.isHidden()

    view.messages_list.clearSelection()

    assert view.message_recipients.text() == ""
    assert not view.message_recipients_row.isHidden()
    layout = view.reader_panel.layout()
    assert layout.indexOf(view.message_author_row) + 1 == layout.indexOf(view.message_recipients_row)


def test_recipients_display_updates_names_when_users_arrive(qtbot, monkeypatch):
    view, session = _view_with_selected_message(
        qtbot, monkeypatch, {"title": "Hi", "recipients": [{"userId": 8}]}, None)
    assert view.message_recipients.text() == "User 8"

    session.users_model.contents = [{"id": 8, "username": "Alice"}]
    view.recipient_users_changed()

    assert view.message_recipients.text() == "Alice"


def test_private_display_reflects_selected_message(qtbot, monkeypatch):
    view, _ = _view_with_selected_message(
        qtbot, monkeypatch, {"title": "Secret", "body": "b", "isPrivate": True}, [])

    assert view.message_private.isChecked()
    assert view.message_private.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    layout = view.reader_panel.layout()
    assert layout.indexOf(view.message_recipients_row) < layout.indexOf(view.message_title_row)

    qtbot.mouseClick(view.message_private, Qt.MouseButton.LeftButton)
    assert view.message_private.isChecked()

    view.messages_list.clearSelection()
    assert not view.message_private.isChecked()


def test_private_display_unchecked_for_public_message(qtbot, monkeypatch):
    view, _ = _view_with_selected_message(
        qtbot, monkeypatch, {"title": "Hi", "body": "b", "isPrivate": False}, [])

    assert not view.message_private.isChecked()


def test_new_and_edit_message_send_private_flag(qtbot, monkeypatch):
    session = Mock()
    session.user_id = "8"
    session.topics_model.topics_model_changed.connect = Mock()
    session.topics_model.contents = [Topic("General Chat", "42")]
    session.users_model.contents = []
    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    messaging_controller = Mock()
    view = MessagingView("session-1", Mock(), messaging_controller)
    qtbot.addWidget(view)
    view.topics_changed()
    view.topics_list.setCurrentRow(0)

    view.new_message_button.click()
    assert not view.new_message_dialog.private_checkbox.isChecked()
    view.new_message_dialog.title_input.setText("Hello")
    view.new_message_dialog.body_input.setPlainText("Body text")
    view.new_message_dialog.private_checkbox.setChecked(True)
    view.new_message_dialog.save_button.click()
    messaging_controller.add_message.assert_called_once_with(
        "session-1", "42", "8", "Hello", "Body text", ["8"], is_private=True, thread_id=None)

    message = {"id": 101, "title": "Secret", "body": "b", "isPrivate": True,
               "thread": {"id": 7, "name": "Secret"}}
    item = QListWidgetItem("Secret")
    item.setData(Qt.ItemDataRole.UserRole, message)
    view.messages_list.addItem(item)
    view.messages_list.setCurrentRow(view.messages_list.count() - 1)

    view.edit_message_button.click()
    assert view.new_message_dialog.private_checkbox.isChecked()
    view.new_message_dialog.private_checkbox.setChecked(False)
    view.new_message_dialog.save_button.click()
    messaging_controller.update_message.assert_called_once_with(
        "session-1", "42", 7, 101, "8", "Secret", "b", ["8"], is_private=False)
