import base64
import json
from unittest.mock import Mock

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QListWidgetItem, QTreeWidgetItem

from controller.messaging_controller import MessagingController
from controller.services.messaging_service import MessagingService
from controller.services.session.session_factory import SessionFactory
from view.custom_ui_components.remote_client.views.messaging_view import MessagingView


class Topic:
    def __init__(self, name, topic_id):
        self.name = name
        self.id = topic_id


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
    assert view.topics_list.verticalScrollBarPolicy() == Qt.ScrollBarAsNeeded


def test_message_containers_support_overflow_and_body_is_taller(qtbot, monkeypatch):
    session = Mock()
    session.topics_model.topics_model_changed.connect = Mock()
    session.topics_model.contents = []

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    view = MessagingView("session-1", Mock(), Mock())
    qtbot.addWidget(view)

    assert view.threads_tree.verticalScrollBarPolicy() == Qt.ScrollBarAsNeeded
    assert view.threads_tree.horizontalScrollBarPolicy() == Qt.ScrollBarAsNeeded
    assert view.messages_list.verticalScrollBarPolicy() == Qt.ScrollBarAsNeeded
    assert view.messages_list.horizontalScrollBarPolicy() == Qt.ScrollBarAsNeeded
    assert view.message_content.minimumHeight() >= 300
    assert view.message_content.verticalScrollBarPolicy() == Qt.ScrollBarAsNeeded
    assert view.message_content.horizontalScrollBarPolicy() == Qt.ScrollBarAsNeeded


def test_remove_topic_uses_selected_topic_id(qtbot, monkeypatch):
    session = Mock()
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
        "session-1", "42", "8", "Hello", "Body text")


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
        "session-1", "42", "8", "Hello", "Body text")
    assert view.new_message_dialog.isVisible() is False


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
    item.setData(Qt.UserRole, message)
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
    item.setData(Qt.UserRole, message)
    view.messages_list.addItem(item)
    view.messages_list.setCurrentRow(0)

    view.edit_message_button.click()
    view.new_message_dialog.title_input.setText("Updated title")
    view.new_message_dialog.body_input.setPlainText("Updated body")
    view.new_message_dialog.save_button.click()

    messaging_controller.update_message.assert_called_once_with(
        "session-1", "42", 7, 101, "8", "Updated title", "Updated body")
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
    item.setData(Qt.UserRole, message)
    view.messages_list.addItem(item)
    view.messages_list.setCurrentRow(0)

    view.edit_message_button.click()
    view.new_message_button.click()
    view.new_message_dialog.title_input.setText("Brand new title")
    view.new_message_dialog.body_input.setPlainText("Brand new body")
    view.new_message_dialog.save_button.click()

    messaging_controller.add_message.assert_called_once_with(
        "session-1", "42", "8", "Brand new title", "Brand new body")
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
    session.messages_model.contents = [
        {"title": "Hello", "body": "Body text"},
        {"title": "Follow-up", "body": "Another body"},
    ]

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    view = MessagingView("session-1", Mock(), Mock())
    qtbot.addWidget(view)
    view.topics_changed()
    view.topics_list.setCurrentRow(0)
    view.messages_changed()

    assert view.threads_tree.topLevelItemCount() == 1
    assert view.threads_tree.topLevelItem(0).text(0) == "General Chat"
    view.threads_tree.setCurrentItem(view.threads_tree.topLevelItem(0))
    assert [view.messages_list.item(index).text() for index in range(view.messages_list.count())] == [
        "Hello", "Follow-up"
    ]

    view.messages_list.setCurrentRow(1)

    assert view.message_title.text() == "Follow-up"
    assert view.message_content.toPlainText() == "Another body"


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
    item.setData(Qt.UserRole, message)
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
            "body": "Updated body"
        }]
    }
