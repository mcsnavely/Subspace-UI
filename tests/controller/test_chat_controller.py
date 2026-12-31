# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json
from unittest.mock import Mock
import pytest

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
    controller.get_room_messages(session.id, "1")
    request_id = service.send_action.call_args.args[1]
    payload = {
        "roomName": "lobby",
        "messages": [{
            "id": 7,
            "roomId": 1,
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

    assert session.chat_model.messages_for_room("1") == payload["messages"]
    assert session.chat_model.last_read_message_id_for_room("1") == 7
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


def test_administrator_room_list_is_requested_and_stored(monkeypatch):
    session = Mock()
    session.id = "server-session"
    session.user_id = "42"
    session.chat_model = ChatModel()
    session.chat_model.is_administrator = True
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
    request = next(call for call in service.send_action.call_args_list
                   if call.args[2] == "GET_ALL_ROOMS")
    assert request.args[3] == {"fromUserId": 42}
    room = {"id": 9, "roomName": "Everywhere", "createdByUserId": 7, "ownerName": "Owner"}
    response = json.dumps({
        "requestId": request.args[1], "responseCode": "OK",
        "payload": base64.b64encode(json.dumps([room]).encode()).decode(),
    })

    listeners[ChatController.ACTIONS.index("GET_ALL_ROOMS")](response)

    assert session.chat_model.administrator_rooms == [room]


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
    controller.get_room_members(session.id, "1")
    assert service.send_action.call_args.args[2] == "GET_ROOM_MEMBERS"
    assert service.send_action.call_args.args[3] == {"roomId": 1, "fromUserId": 42}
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

    assert session.chat_model.members_for_room("1") == members


def test_all_existing_room_actions_send_ids_not_names(monkeypatch):
    session = Mock(id="session", user_id="42")
    monkeypatch.setattr("controller.chat_controller.SessionFactory.instance",
                        lambda: Mock(get_session=Mock(return_value=session)))
    service = Mock()
    controller = ChatController(service)
    for method in ("join_room", "ignore_room_invite", "leave_room", "delete_room",
                   "get_room_messages", "get_room_members"):
        getattr(controller, method)(session.id, "17")
        assert service.send_action.call_args.args[3] == {"roomId": 17, "fromUserId": 42}
    controller.send_message(session.id, "17", "hello")
    assert service.send_action.call_args.args[3] == {"roomId": 17, "fromUserId": 42, "message": "hello"}
    controller.invite_to_room(session.id, "17", [51])
    assert service.send_action.call_args.args[3] == {"roomId": 17, "fromUserId": 42, "inviteeUserIds": [51]}
    controller.get_messages(session.id, "17", 1234)
    assert service.send_action.call_args.args[3] == {"roomId": 17, "fromUserId": 42, "sinceEpochMs": 1234}
    controller.kick_room_member(session.id, "17", 51)
    assert service.send_action.call_args.args[2] == "KICK_ROOM_MEMBER"
    assert service.send_action.call_args.args[3] == {
        "roomId": 17, "fromUserId": 42, "targetUserId": 51}
    controller.start_room(session.id, "testing")
    assert service.send_action.call_args.args[3] == {
        "roomKey": "testing", "fromUserId": 42, "inviteeUserIds": []}
    with pytest.raises(ValueError, match="numeric Room ID"):
        controller.join_room(session.id, "testing")


def test_created_room_response_emits_room_id_for_selection(monkeypatch, qtbot):
    session = Mock(id="session", user_id="42", chat_model=ChatModel())
    monkeypatch.setattr("controller.chat_controller.SessionFactory.instance",
                        lambda: Mock(get_session=Mock(return_value=session)))
    service = Mock()
    controller = ChatController(service)
    controller.register_session(session)
    controller.start_room(session.id, "testing")
    request_id = service.send_action.call_args.args[1]
    callback = session.network.add_message_listener.call_args_list[0].args[1]
    with qtbot.waitSignal(controller.action_completed) as signal:
        callback(json.dumps({
            "requestId": request_id, "responseCode": "OK",
            "payload": base64.b64encode(json.dumps({
                "id": 17, "roomName": "testing", "createdByUserId": 42, "ownerName": "Me"}).encode()).decode()}))
    assert signal.args == [session.id, "START_ROOM", "17", "OK", ""]


def test_same_named_rooms_store_responses_under_separate_ids(monkeypatch):
    session = Mock(id="session", user_id="42", chat_model=ChatModel())
    monkeypatch.setattr("controller.chat_controller.SessionFactory.instance",
                        lambda: Mock(get_session=Mock(return_value=session)))
    service = Mock()
    controller = ChatController(service)
    controller.register_session(session)
    callback = session.network.add_message_listener.call_args_list[
        ChatController.ACTIONS.index("GET_ROOM_MESSAGES_WITH_READ_POSITION")].args[1]
    for room_id, text in (("1", "first owner's message"), ("17", "second owner's message")):
        controller.get_room_messages(session.id, room_id)
        request_id = service.send_action.call_args.args[1]
        callback(json.dumps({
            "requestId": request_id, "responseCode": "OK",
            "payload": base64.b64encode(json.dumps({
                "roomName": "testing", "roomId": int(room_id),
                "messages": [{"id": int(room_id), "message": text}]}).encode()).decode()}))
    assert session.chat_model.messages_for_room("1")[0]["message"] == "first owner's message"
    assert session.chat_model.messages_for_room("17")[0]["message"] == "second owner's message"
