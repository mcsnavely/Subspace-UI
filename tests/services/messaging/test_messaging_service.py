import base64
import json
from unittest.mock import Mock

from controller.services.messaging_service import MessagingService


def test_add_message_topic_sends_message_board_payload(monkeypatch):
    network = Mock()
    session = Mock(network=network)
    session_factory = Mock()
    session_factory.get_session.return_value = session

    monkeypatch.setattr(
        "controller.services.messaging_service.SessionFactory.instance",
        Mock(return_value=session_factory))

    MessagingService(network).add_message_topic("session-1", "General Chat")

    message = json.loads(network.send_bytes.call_args.args[0].decode("utf-8"))
    assert message["requestId"] == "session-1"
    assert message["targetKey"] == "MessageBoardComponent"
    assert message["targetAction"] == "ADD_TOPIC"
    assert json.loads(base64.b64decode(message["payload"])) == {
        "topics": [{"name": "General Chat"}]
    }


def test_remove_message_topic_sends_topic_id(monkeypatch):
    network = Mock()
    session = Mock(network=network)
    session_factory = Mock()
    session_factory.get_session.return_value = session

    monkeypatch.setattr(
        "controller.services.messaging_service.SessionFactory.instance",
        Mock(return_value=session_factory))

    MessagingService(network).remove_message_topic("session-1", "42")

    message = json.loads(network.send_bytes.call_args.args[0].decode("utf-8"))
    assert message["targetKey"] == "MessageBoardComponent"
    assert message["targetAction"] == "DELETE_TOPIC"
    assert json.loads(base64.b64decode(message["payload"])) == {
        "topics": [{"id": 42}]
    }


def test_update_message_topic_sends_topic_id_and_name(monkeypatch):
    network = Mock()
    session = Mock(network=network)
    session_factory = Mock()
    session_factory.get_session.return_value = session

    monkeypatch.setattr(
        "controller.services.messaging_service.SessionFactory.instance",
        Mock(return_value=session_factory))

    MessagingService(network).update_message_topic("session-1", "42", "Updated Name")

    message = json.loads(network.send_bytes.call_args.args[0].decode("utf-8"))
    assert message["targetKey"] == "MessageBoardComponent"
    assert message["targetAction"] == "UPDATE_TOPIC"
    assert json.loads(base64.b64decode(message["payload"])) == {
        "topics": [{"id": 42, "name": "Updated Name"}]
    }


def test_add_message_sends_selected_topic_payload(monkeypatch):
    network = Mock()
    session = Mock(network=network)
    session_factory = Mock()
    session_factory.get_session.return_value = session

    monkeypatch.setattr(
        "controller.services.messaging_service.SessionFactory.instance",
        Mock(return_value=session_factory))

    MessagingService(network).add_message("session-1", "42", "8", "Hello", "Body text")

    message = json.loads(network.send_bytes.call_args.args[0].decode("utf-8"))
    assert message["targetKey"] == "MessageBoardComponent"
    assert message["targetAction"] == "ADD_MESSAGE"
    assert json.loads(base64.b64decode(message["payload"])) == {
        "topicId": 42,
        "messages": [{
            "id": 0,
            "private": False,
            "authorUserId": 8,
            "title": "Hello",
            "body": "Body text"
        }]
    }


def test_get_messages_by_topic_sends_topic_id(monkeypatch):
    network = Mock()
    session = Mock(network=network)
    session_factory = Mock()
    session_factory.get_session.return_value = session

    monkeypatch.setattr(
        "controller.services.messaging_service.SessionFactory.instance",
        Mock(return_value=session_factory))

    MessagingService(network).get_messages_by_topic("session-1", "42")

    message = json.loads(network.send_bytes.call_args.args[0].decode("utf-8"))
    assert message["targetAction"] == "GET_MESSAGES_BY_TOPIC"
    assert json.loads(base64.b64decode(message["payload"])) == {"topicId": 42}


def test_update_message_sends_message_id_and_updated_fields(monkeypatch):
    network = Mock()
    session = Mock(network=network)
    session_factory = Mock()
    session_factory.get_session.return_value = session

    monkeypatch.setattr(
        "controller.services.messaging_service.SessionFactory.instance",
        Mock(return_value=session_factory))

    MessagingService(network).update_message(
        "session-1", "42", "7", "101", "8", "Updated title", "Updated body")

    message = json.loads(network.send_bytes.call_args.args[0].decode("utf-8"))
    assert message["targetKey"] == "MessageBoardComponent"
    assert message["targetAction"] == "UPDATE_MESSAGE"
    assert json.loads(base64.b64decode(message["payload"])) == {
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


def test_delete_message_sends_topic_id_and_message_id(monkeypatch):
    network = Mock()
    session = Mock(network=network)
    session_factory = Mock()
    session_factory.get_session.return_value = session

    monkeypatch.setattr(
        "controller.services.messaging_service.SessionFactory.instance",
        Mock(return_value=session_factory))

    MessagingService(network).delete_message("session-1", "42", "101")

    message = json.loads(network.send_bytes.call_args.args[0].decode("utf-8"))
    assert message["requestId"] == "session-1"
    assert message["targetKey"] == "MessageBoardComponent"
    assert message["targetAction"] == "DELETE_MESSAGE"
    assert json.loads(base64.b64decode(message["payload"])) == {
        "topicId": 42,
        "messages": [{"id": 101}]
    }
