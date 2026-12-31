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


@pytest.fixture
def chat(monkeypatch):
    session = Mock(id="push-session", user_id="42", chat_model=ChatModel())
    monkeypatch.setattr("controller.chat_controller.SessionFactory.instance",
                        lambda: Mock(get_session=Mock(return_value=session)))
    service = Mock()
    controller = ChatController(service)
    controller.register_session(session)
    return session, service, controller


def reply(session, service, action, payload, code="OK"):
    request_id = next(call.args[1] for call in reversed(service.send_action.call_args_list)
                      if call.args[2] == action)
    callback = session.network.add_message_listener.call_args_list[
        ChatController.ACTIONS.index(action)].args[1]
    callback(json.dumps({"requestId": request_id, "responseCode": code,
                         "payload": base64.b64encode(json.dumps(payload).encode()).decode()}))


def message(message_id):
    return {"id": message_id, "roomId": 17, "fromUserId": 42,
            "message": f"Message {message_id}", "createdAtEpochMs": message_id}


def test_push_and_fetch_merge_without_duplicates_or_skipping_cursor_gaps(chat, qtbot):
    session, service, controller = chat
    session.chat_model.push_enabled = True
    pushed = session.network.add_message_listener.call_args_list[len(ChatController.ACTIONS)].args[1]
    for message_id in (11, 11):
        pushed(json.dumps({"payload": message(message_id)}))
    qtbot.waitUntil(lambda: len(session.chat_model.messages_for_room("17")) == 1)
    controller.get_room_messages(session.id, "17")
    assert service.send_action.call_args.args[2] == "GET_ROOM_MESSAGES_WITH_READ_POSITION"
    reply(session, service, "GET_ROOM_MESSAGES_WITH_READ_POSITION", {
        "messages": [message(7), message(9), message(11)], "lastReadMessageId": 4})
    assert [item["id"] for item in session.chat_model.messages_for_room("17")] == [7, 9, 11]
    assert session.chat_model.last_read_message_id_for_room("17") == 4
    pushed(json.dumps({"payload": message(15)}))
    qtbot.waitUntil(lambda: len(session.chat_model.messages_for_room("17")) == 4)
    controller.get_room_messages(session.id, "17")
    assert service.send_action.call_args.args[2] == "GET_MESSAGES_AFTER_ID"
    assert service.send_action.call_args.args[3]["afterMessageId"] == 11
    reply(session, service, "GET_MESSAGES_AFTER_ID", [message(13), message(15)])
    controller.send_message(session.id, "17", "new")
    offset = service.send_action.call_count
    reply(session, service, "SEND_MESSAGE", {})
    assert service.send_action.call_count == offset


def test_capability_confirmation_enables_push_and_stops_timeout(chat, qtbot):
    session, service, controller = chat
    controller.refresh_rooms(session.id)
    with qtbot.waitSignal(controller.push_mode_changed) as signal:
        reply(session, service, "GET_CHAT_CAPABILITIES", {
            "messagePush": True, "messageIdCursor": True, "explicitReadPosition": True})
    assert signal.args == [session.id, True]
    assert session.chat_model.push_enabled is True


def test_older_or_unauthorized_server_keeps_legacy_polling(chat, qtbot, capsys):
    session, service, controller = chat
    controller.refresh_rooms(session.id)
    with qtbot.waitSignal(controller.push_mode_changed):
        reply(session, service, "GET_CHAT_CAPABILITIES", {}, "NOT_AUTHORIZED")
    assert session.chat_model.push_enabled is False
    controller.get_room_messages(session.id, "17")
    assert service.send_action.call_args.args[2] == "GET_ROOM_MESSAGES_WITH_READ_POSITION"
    assert "using polling" in capsys.readouterr().out


def test_malformed_push_fails_explicitly(chat):
    session, _, _ = chat
    callback = session.network.add_message_listener.call_args_list[len(ChatController.ACTIONS)].args[1]
    with pytest.raises(ValueError, match="Invalid pushed"):
        callback(json.dumps({"payload": {"id": True}}))
    assert session.chat_model.messages_for_room("17") == []


def test_kick_push_removes_room_from_requesting_session(chat):
    session, _, _ = chat
    session.chat_model.joined_rooms = [
        {"id": 17, "roomName": "removed"}, {"id": 18, "roomName": "kept"}]
    callback = session.network.add_message_listener.call_args_list[len(ChatController.ACTIONS) + 1].args[1]

    callback(json.dumps({"payload": base64.b64encode(
        json.dumps({"roomId": 17}).encode()).decode()}))

    assert session.chat_model.joined_rooms == [{"id": 18, "roomName": "kept"}]


def test_deleted_room_push_clears_caches_and_ignores_outstanding_responses(chat, qtbot):
    session, service, controller = chat
    removed = {"id": 17, "roomName": "removed"}
    kept = {"id": 18, "roomName": "kept"}
    session.chat_model.created_rooms = [removed, kept]
    session.chat_model.joined_rooms = [removed, kept]
    session.chat_model.administrator_rooms = [removed, kept]
    session.chat_model.is_administrator = True
    session.chat_model.set_messages_for_room("17", [message(7)])
    session.chat_model.set_members_for_room("17", [{"userId": 42}])
    session.chat_model.set_last_read_message_id_for_room("17", 7)
    controller.refresh_rooms(session.id)
    controller.get_room_messages(session.id, "17")
    callback = session.network.add_message_listener.call_args_list[len(ChatController.ACTIONS) + 2].args[1]
    with qtbot.waitSignal(controller.room_deleted) as signal:
        callback(json.dumps({"payload": {"roomId": 17}}))
    assert signal.args == [session.id, "17"]
    reply(session, service, "GET_CREATED_ROOMS", [removed, kept])
    reply(session, service, "GET_JOINED_ROOMS", [removed, kept])
    reply(session, service, "GET_ALL_ROOMS", [removed, kept])
    reply(session, service, "GET_ROOM_MESSAGES_WITH_READ_POSITION", {
        "messages": [message(7)], "lastReadMessageId": 7})
    assert session.chat_model.created_rooms == [kept]
    assert session.chat_model.joined_rooms == [kept]
    assert session.chat_model.administrator_rooms == [kept]
    assert session.chat_model.messages_for_room("17") == []
    assert session.chat_model.members_for_room("17") == []
    assert session.chat_model.last_read_message_id_for_room("17") == 0
    pushed = session.network.add_message_listener.call_args_list[len(ChatController.ACTIONS)].args[1]
    pushed(json.dumps({"payload": message(9)}))
    qtbot.wait(10)
    assert session.chat_model.messages_for_room("17") == []


@pytest.mark.parametrize("payload", [{}, {"roomId": True}, {"roomId": 0}, {"roomId": "17"}])
def test_invalid_room_deletion_push_is_rejected(chat, payload):
    session, _, _ = chat
    callback = session.network.add_message_listener.call_args_list[len(ChatController.ACTIONS) + 2].args[1]
    with pytest.raises(ValueError, match="Invalid pushed chat room removal"):
        callback(json.dumps({"payload": payload}))
