import json
from unittest.mock import Mock

from controller.messaging_controller import MessagingController


def test_topic_added_requests_topics_again():
    service = Mock()
    service.network = Mock()
    controller = MessagingController(service)

    response = json.dumps({"requestId": "session-1"})
    controller.topic_added(response)

    service.get_all_message_topics.assert_called_once_with("session-1")


def test_topic_deleted_requests_topics_again():
    service = Mock()
    service.network = Mock()
    controller = MessagingController(service)

    controller.topic_deleted('{"requestId":"session-1"}')

    service.get_all_message_topics.assert_called_once_with("session-1")


def test_topic_updated_requests_topics_again():
    service = Mock()
    service.network = Mock()
    controller = MessagingController(service)

    controller.topic_updated('{"requestId":"session-1"}')

    service.get_all_message_topics.assert_called_once_with("session-1")


def test_message_added_requests_topics_again():
    service = Mock()
    service.network = Mock()
    controller = MessagingController(service)

    controller.message_added('{"requestId":"session-1"}')

    service.get_all_message_topics.assert_called_once_with("session-1")


def test_received_messages_by_topic_updates_session_model(monkeypatch):
    service = Mock()
    service.network = Mock()
    controller = MessagingController(service)
    session = Mock()
    session.messages_model.contents = []
    monkeypatch.setattr(
        "controller.messaging_controller.SessionFactory.instance",
        Mock(return_value=Mock(get_session=Mock(return_value=session))))

    payload = '[{"title":"Hello","body":"Body"}]'
    import base64
    response = json.dumps({
        "requestId": "session-1",
        "payload": base64.b64encode(payload.encode()).decode()
    })
    controller.received_messages_by_topic(response)

    assert session.messages_model.contents == [{"title": "Hello", "body": "Body"}]