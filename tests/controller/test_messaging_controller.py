import json
import base64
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


def test_update_message_delegates_to_service():
    service = Mock()
    service.network = Mock()
    controller = MessagingController(service)

    controller.update_message(
        "session-1", "42", "7", "101", "8", "Updated title", "Updated body", ["8", "23"])

    service.update_message.assert_called_once_with(
        "session-1", "42", "7", "101", "8", "Updated title", "Updated body", ["8", "23"], is_private=False)


def test_message_updated_requests_messages_by_topic_when_topic_known():
    service = Mock()
    service.network = Mock()
    controller = MessagingController(service)

    controller.update_message("session-1", "42", "7", "101", "8", "Updated title", "Updated body")
    controller.message_updated('{"requestId":"session-1"}')

    service.get_messages_by_topic.assert_called_once_with("session-1", "42")


def test_message_updated_requests_topics_again_when_topic_unknown():
    service = Mock()
    service.network = Mock()
    controller = MessagingController(service)

    controller.message_updated('{"requestId":"session-1"}')

    service.get_all_message_topics.assert_called_once_with("session-1")


def test_message_added_requests_messages_by_topic_when_topic_known():
    service = Mock()
    service.network = Mock()
    controller = MessagingController(service)

    controller.add_message("session-1", "42", "8", "Hello", "Body text")
    controller.message_added('{"requestId":"session-1"}')

    service.get_messages_by_topic.assert_called_once_with("session-1", "42")


def test_delete_message_delegates_to_service():
    service = Mock()
    service.network = Mock()
    controller = MessagingController(service)

    controller.delete_message("session-1", "42", "101")

    service.delete_message.assert_called_once_with("session-1", "42", "101")


def test_message_deleted_requests_messages_by_topic():
    service = Mock()
    service.network = Mock()
    controller = MessagingController(service)

    controller.delete_message("session-1", "42", "101")
    controller.message_deleted('{"requestId":"session-1"}')

    service.get_messages_by_topic.assert_called_once_with("session-1", "42")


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


def test_received_all_users_updates_remote_session_model(monkeypatch):
    service = Mock()
    service.network = Mock()
    controller = MessagingController(service)
    session = Mock()
    session.users_model.contents = []
    monkeypatch.setattr(
        "controller.messaging_controller.SessionFactory.instance",
        Mock(return_value=Mock(get_session=Mock(return_value=session))))
    users = [{"id": 8, "username": "AdminGUI.User"}, {"id": 23, "username": "Test.User"}]
    response = json.dumps({
        "requestId": "session-1",
        "payload": base64.b64encode(json.dumps(users).encode()).decode()
    })

    controller.received_all_users(response)

    assert session.users_model.contents == users

def test_add_and_update_message_pass_private_flag_to_service():
    service = Mock()
    service.network = Mock()
    controller = MessagingController(service)

    controller.add_message("session-1", "42", "8", "Hello", "Body text", ["8"], is_private=True, thread_id="7")
    controller.update_message("session-1", "42", "7", "101", "8", "Title", "Body", ["8"], is_private=True)

    service.add_message.assert_called_once_with(
        "session-1", "42", "8", "Hello", "Body text", ["8"], is_private=True, thread_id="7")
    service.update_message.assert_called_once_with(
        "session-1", "42", "7", "101", "8", "Title", "Body", ["8"], is_private=True)
