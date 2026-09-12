from unittest.mock import Mock

from controller.services.session.session_factory import SessionFactory
from view.custom_ui_components.remote_client.views.messaging_view import MessagingView


class Topic:
    def __init__(self, name, topic_id):
        self.name = name
        self.id = topic_id


def test_message_entry_controls_are_disabled_without_topic_selection(qtbot, monkeypatch):
    session = Mock()
    session.topics_model.topics_model_changed.connect = Mock()
    session.topics_model.contents = [Topic("General", "1")]

    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _session_id: session)
    view = MessagingView("session-1", Mock(), Mock())
    qtbot.addWidget(view)

    assert view.message_title.isEnabled() is False
    assert view.message_content.isEnabled() is False
    assert view.new_message_button.isEnabled() is False
    assert view.edit_message_button.isEnabled() is False
    assert view.remove_message_button.isEnabled() is False