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