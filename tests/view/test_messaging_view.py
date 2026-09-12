from unittest.mock import Mock

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QTreeWidgetItem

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
    messaging_controller.get_messages_by_topic.assert_called_once_with("session-1", "42")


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