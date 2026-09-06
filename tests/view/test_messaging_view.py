from unittest.mock import Mock

from PyQt5.QtCore import Qt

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

    assert [view.topics_list.item(index).text() for index in range(view.topics_list.count())] == [
        "Alpha", "beta", "zeta"
    ]
    assert view.topics_list.verticalScrollBarPolicy() == Qt.ScrollBarAsNeeded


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
    view.remove_topic()

    messaging_controller.delete_topic.assert_called_once_with("session-1", "42")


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