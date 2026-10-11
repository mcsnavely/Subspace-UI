import base64
import json
from unittest.mock import Mock

from controller.chat_controller import ChatController
from model.chat_model import ChatModel


def test_room_messages_are_stored_on_the_requesting_session(monkeypatch):
    session = Mock()
    session.id = "server-session"
    session.user_id = "42"
    session.chat_model = ChatModel()
    listeners = {}
    session.network.add_message_listener.side_effect = lambda matcher, callback: listeners.setdefault(
        len(listeners), callback)
    service = Mock()
    controller = ChatController(service)
    session_factory = Mock()
    session_factory.get_session.return_value = session
    monkeypatch.setattr("controller.chat_controller.SessionFactory.instance", lambda: session_factory)

    controller.register_session(session)
    controller.get_room_messages(session.id, "lobby")
    request_id = service.send_action.call_args.args[1]
    payload = {
        "roomName": "lobby",
        "messages": [{
            "id": 7,
            "roomKey": "lobby",
            "fromUserId": 42,
            "message": "hello",
            "createdAtEpochMs": 1234,
        }],
        "lastReadMessageId": 7,
        "lastReadEpochMs": 1234,
    }
    response = json.dumps({
        "requestId": request_id,
        "payload": base64.b64encode(json.dumps(payload).encode()).decode(),
        "responseCode": "OK",
    })

    listeners[ChatController.ACTIONS.index("GET_ROOM_MESSAGES_WITH_READ_POSITION")](response)

    assert session.chat_model.messages_for_room("lobby") == payload["messages"]
    assert session.chat_model.messages_for_room("another server room") == []


def test_missing_room_lists_clear_the_session_model(monkeypatch):
    session = Mock()
    session.id = "server-session"
    session.user_id = "42"
    session.chat_model = ChatModel()
    session.chat_model.created_rooms = [{"id": 1, "roomName": "old"}]
    listeners = {}
    session.network.add_message_listener.side_effect = lambda matcher, callback: listeners.setdefault(
        len(listeners), callback)
    service = Mock()
    controller = ChatController(service)
    session_factory = Mock()
    session_factory.get_session.return_value = session
    monkeypatch.setattr("controller.chat_controller.SessionFactory.instance", lambda: session_factory)

    controller.register_session(session)
    controller.refresh_rooms(session.id)
    request_id = service.send_action.call_args_list[0].args[1]
    response = json.dumps({"requestId": request_id, "responseCode": "NOT_FOUND"})

    listeners[ChatController.ACTIONS.index("GET_CREATED_ROOMS")](response)

    assert session.chat_model.created_rooms == []


def test_room_members_are_stored_on_the_requesting_session(monkeypatch):
    session = Mock()
    session.id = "server-session"
    session.user_id = "42"
    session.chat_model = ChatModel()
    listeners = {}
    session.network.add_message_listener.side_effect = lambda matcher, callback: listeners.setdefault(
        len(listeners), callback)
    service = Mock()
    controller = ChatController(service)
    session_factory = Mock()
    session_factory.get_session.return_value = session
    monkeypatch.setattr("controller.chat_controller.SessionFactory.instance", lambda: session_factory)

    controller.register_session(session)
    controller.get_room_members(session.id, "lobby")
    assert service.send_action.call_args.args[2] == "GET_ROOM_MEMBERS"
    assert service.send_action.call_args.args[3] == {"roomKey": "lobby", "fromUserId": 42}
    request_id = service.send_action.call_args.args[1]
    members = [
        {"userId": 42, "userName": "me", "status": "ONLINE"},
        {"userId": 7, "userName": "away", "status": "OFFLINE"},
    ]
    response = json.dumps({
        "requestId": request_id,
        "payload": base64.b64encode(json.dumps(members).encode()).decode(),
        "responseCode": "OK",
    })

    listeners[ChatController.ACTIONS.index("GET_ROOM_MEMBERS")](response)

    assert session.chat_model.members_for_room("lobby") == members
