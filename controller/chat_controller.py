# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import json
from uuid import uuid4

from PyQt6.QtCore import QObject, pyqtSignal, QTimer, Qt

from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.services.session.session_factory import SessionFactory
from controller.services.session.remote_session import RemoteSession
from utils.utilities import decode_and_parse


class ChatController(QObject):
    action_completed = pyqtSignal(str, str, str, str, str)
    push_mode_changed = pyqtSignal(str, bool)
    message_pushed = pyqtSignal(str, object)
    room_kicked = pyqtSignal(str, str)
    room_deleted = pyqtSignal(str, str)

    ACTIONS = (
        "START_ROOM",
        "JOIN_ROOM",
        "INVITE_TO_ROOM",
        "IGNORE_ROOM_INVITE",
        "LEAVE_ROOM",
        "DELETE_ROOM",
        "GET_CREATED_ROOMS",
        "GET_JOINED_ROOMS",
        "GET_ALL_ROOMS",
        "GET_ROOM_MESSAGES_WITH_READ_POSITION",
        "SEND_MESSAGE",
        "GET_MESSAGES",
        "GET_ROOM_MEMBERS",
        "GET_CHAT_CAPABILITIES",
        "GET_MESSAGES_AFTER_ID",
        "MARK_ROOM_READ",
        "KICK_ROOM_MEMBER",
    )

    def __init__(self, chat_service):
        super().__init__()
        self.__chat_service = chat_service
        self.__registered_sessions = set()
        self.__pending_requests = {}
        self.__deleted_for_pending = {}
        self.__deleted_rooms = {}
        self.__capability_timers = {}
        self.__capabilities_requested = set()
        self.__history_cursors = {}
        self.__read_position_loaded = set()
        self.__read_position_pending = set()
        self.message_pushed.connect(self.__apply_push, Qt.ConnectionType.QueuedConnection)
        self.push_mode_changed.connect(self.__stop_capability_timer, Qt.ConnectionType.QueuedConnection)

    def register_session(self, session: RemoteSession) -> None:
        if session.id in self.__registered_sessions:
            return

        self.__registered_sessions.add(session.id)
        for action in self.ACTIONS:
            session.network.add_message_listener(
                MessageMatcherBuilder(False)
                .having("targetAction", action)
                .build(),
                lambda response, registered_action=action: self.__received_response(
                    response, registered_action))
        session.network.add_message_listener(
            MessageMatcherBuilder(False).having("originator", "ChatComponent")
            .having("targetAction", "CHAT_MESSAGE").having("processingKey", "no_reply").build(),
            lambda response: self.__received_push(session.id, response))
        session.network.add_message_listener(
            MessageMatcherBuilder(False).having("originator", "ChatComponent")
            .having("targetAction", "CHAT_ROOM_KICKED").having("processingKey", "no_reply").build(),
            lambda response: self.__received_room_kicked(session.id, response))
        session.network.add_message_listener(
            MessageMatcherBuilder(False).having("originator", "ChatComponent")
            .having("targetAction", "CHAT_ROOM_DELETED").having("processingKey", "no_reply").build(),
            lambda response: self.__received_room_deleted(session.id, response))

    def __check_capabilities(self, session):
        if session.id in self.__capabilities_requested:
            return
        self.__capabilities_requested.add(session.id)
        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.timeout.connect(lambda: self.__push_unavailable(
            session.id, "Chat capability check timed out; using polling."))
        self.__capability_timers[session.id] = timer
        timer.start(5000)
        self.__send(session.id, "GET_CHAT_CAPABILITIES", {"fromUserId": self.__user_id(session)})

    def __stop_capability_timer(self, session_id, _enabled):
        timer = self.__capability_timers.get(session_id)
        if timer is not None:
            timer.stop()

    def __push_unavailable(self, session_id, error):
        print(error)
        self.push_mode_changed.emit(session_id, False)

    def __received_push(self, session_id, response):
        response = response.decode("utf-8") if isinstance(response, bytes) else response
        payload = decode_and_parse(json.loads(response).get("payload", ""))
        if not isinstance(payload, dict) or any(
                not isinstance(payload.get(field), int) or isinstance(payload[field], bool) or payload[field] <= 0
                for field in ("id", "roomId", "fromUserId")) or not isinstance(payload.get("message"), str) or \
                not isinstance(payload.get("createdAtEpochMs"), int) or payload["createdAtEpochMs"] < 0:
            raise ValueError("Invalid pushed chat message")
        self.message_pushed.emit(session_id, payload)

    def __apply_push(self, session_id, message):
        session = SessionFactory.instance().get_session(session_id)
        if session is not None and str(message["roomId"]) not in self.__deleted_rooms.get(session_id, set()):
            session.chat_model.append_messages_for_room(str(message["roomId"]), [message])

    @staticmethod
    def __room_id_from_push(response):
        response = response.decode("utf-8") if isinstance(response, bytes) else response
        payload = decode_and_parse(json.loads(response).get("payload", ""))
        room_id = payload.get("roomId") if isinstance(payload, dict) else None
        if not isinstance(room_id, int) or isinstance(room_id, bool) or room_id <= 0:
            raise ValueError("Invalid pushed chat room removal")
        return str(room_id)

    def __received_room_kicked(self, session_id, response):
        room_key = self.__room_id_from_push(response)
        session = SessionFactory.instance().get_session(session_id)
        if session is not None:
            session.chat_model.joined_rooms = [
                room for room in session.chat_model.joined_rooms
                if str(room.get("id")) != room_key]
        self.room_kicked.emit(session_id, room_key)

    def __received_room_deleted(self, session_id, response):
        room_key = self.__room_id_from_push(response)
        session = SessionFactory.instance().get_session(session_id)
        if session is None:
            return
        self.__deleted_rooms.setdefault(session_id, set()).add(room_key)
        for request_id, (pending_session, _, _) in list(self.__pending_requests.items()):
            if pending_session == session_id:
                self.__deleted_for_pending.setdefault(request_id, set()).add(room_key)
        key = (session_id, room_key)
        self.__history_cursors.pop(key, None)
        self.__read_position_loaded.discard(key)
        self.__read_position_pending.discard(key)
        session.chat_model.remove_room(room_key)
        self.room_deleted.emit(session_id, room_key)

    def refresh_rooms(self, session_id: str) -> None:
        session = SessionFactory.instance().get_session(session_id)
        if session is None:
            raise RuntimeError("Cannot refresh chat rooms for an inactive session")
        user_id = self.__user_id(session)
        self.__send(session_id, "GET_CREATED_ROOMS", {"fromUserId": user_id})
        self.__send(session_id, "GET_JOINED_ROOMS", {"fromUserId": user_id})
        if session.chat_model.is_administrator:
            self.get_all_rooms(session_id)
        self.__check_capabilities(session)

    def get_all_rooms(self, session_id: str) -> None:
        session = SessionFactory.instance().get_session(session_id)
        if session is None:
            raise RuntimeError("Cannot retrieve all chat rooms for an inactive session")
        if not session.chat_model.is_administrator:
            return
        self.__send(session_id, "GET_ALL_ROOMS", {"fromUserId": self.__user_id(session)})

    def start_room(self, session_id: str, room_key: str) -> None:
        self.__send(session_id, "START_ROOM", {
            "roomKey": room_key,
            "fromUserId": self.__user_id_for(session_id),
            "inviteeUserIds": [],
        })

    def join_room(self, session_id: str, room_key: str) -> None:
        self.__send_room_action(session_id, "JOIN_ROOM", room_key)

    def ignore_room_invite(self, session_id: str, room_key: str) -> None:
        self.__send_room_action(session_id, "IGNORE_ROOM_INVITE", room_key)

    def leave_room(self, session_id: str, room_key: str) -> None:
        self.__send_room_action(session_id, "LEAVE_ROOM", room_key)

    def kick_room_member(self, session_id: str, room_key: str, target_user_id: int) -> None:
        self.__send(session_id, "KICK_ROOM_MEMBER", {
            **self.__room_identity(room_key),
            "fromUserId": self.__user_id_for(session_id),
            "targetUserId": int(target_user_id),
        })

    def delete_room(self, session_id: str, room_key: str) -> None:
        self.__send_room_action(session_id, "DELETE_ROOM", room_key)

    def invite_to_room(self, session_id: str, room_key: str, invitee_user_ids: list) -> None:
        if not invitee_user_ids:
            raise ValueError("Select at least one user to invite")
        self.__send(session_id, "INVITE_TO_ROOM", {
            **self.__room_identity(room_key),
            "fromUserId": self.__user_id_for(session_id),
            "inviteeUserIds": [int(user_id) for user_id in invitee_user_ids],
        })

    def send_message(self, session_id: str, room_key: str, message: str) -> None:
        self.__send(session_id, "SEND_MESSAGE", {
            **self.__room_identity(room_key),
            "fromUserId": self.__user_id_for(session_id),
            "message": message,
        })

    def get_room_messages(self, session_id: str, room_key: str) -> None:
        session = SessionFactory.instance().get_session(session_id)
        if session is None:
            raise RuntimeError("Cannot retrieve chat for an inactive session")
        key = (session_id, room_key)
        if session.chat_model.push_enabled and key in self.__read_position_loaded:
            self.__send(session_id, "GET_MESSAGES_AFTER_ID", {
                **self.__room_identity(room_key), "fromUserId": self.__user_id(session),
                "afterMessageId": self.__history_cursors.get(key, 0)})
        else:
            if key in self.__read_position_pending:
                return
            self.__read_position_pending.add(key)
            try:
                self.__send_room_action(session_id, "GET_ROOM_MESSAGES_WITH_READ_POSITION", room_key)
            except (OSError, RuntimeError, ValueError):
                self.__read_position_pending.discard(key)
                raise

    def mark_room_read(self, session_id, room_key, message_id):
        self.__send(session_id, "MARK_ROOM_READ", {
            **self.__room_identity(room_key), "fromUserId": self.__user_id_for(session_id),
            "id": int(message_id)})

    def get_messages(self, session_id: str, room_key: str, since_epoch_ms: int) -> None:
        self.__send(session_id, "GET_MESSAGES", {
            **self.__room_identity(room_key),
            "fromUserId": self.__user_id_for(session_id),
            "sinceEpochMs": int(since_epoch_ms),
        })

    def get_room_members(self, session_id: str, room_key: str) -> None:
        self.__send_room_action(session_id, "GET_ROOM_MEMBERS", room_key)

    def __send_room_action(self, session_id: str, action: str, room_key: str) -> None:
        self.__send(session_id, action, {
            **self.__room_identity(room_key),
            "fromUserId": self.__user_id_for(session_id),
        })

    def __send(self, session_id: str, action: str, payload: dict) -> None:
        request_id = str(uuid4())
        self.__pending_requests[request_id] = (
            session_id, action, str(payload.get("roomId", payload.get("roomKey", ""))))
        try:
            self.__chat_service.send_action(session_id, request_id, action, payload)
        except (OSError, RuntimeError, ValueError):
            self.__pending_requests.pop(request_id, None)
            self.__deleted_for_pending.pop(request_id, None)
            raise

    def __received_response(self, response, action: str) -> None:
        response = response.decode("utf-8") if isinstance(response, bytes) else response
        response_json = json.loads(response)
        request_id = response_json.get("requestId", "")
        request = self.__pending_requests.pop(request_id, None)
        deleted_rooms = self.__deleted_for_pending.pop(request_id, set())
        if request is None:
            return

        session_id, requested_action, room_key = request
        if action == "GET_ROOM_MESSAGES_WITH_READ_POSITION":
            self.__read_position_pending.discard((session_id, room_key))
        session = SessionFactory.instance().get_session(session_id)
        if session is None:
            return

        response_code = response_json.get("responseCode", "")
        payload = decode_and_parse(response_json.get("payload", ""))
        if action in {"GET_CREATED_ROOMS", "GET_JOINED_ROOMS", "GET_ALL_ROOMS"} and isinstance(payload, list):
            payload = [room for room in payload if str(room.get("id")) not in deleted_rooms]
            for room in payload:
                self.__deleted_rooms.get(session_id, set()).discard(str(room.get("id")))
        elif room_key in deleted_rooms and action not in {"DELETE_ROOM"}:
            self.action_completed.emit(session_id, requested_action, room_key, "NOT_FOUND", "")
            return

        if action == "GET_CHAT_CAPABILITIES":
            # Response handlers run on the network thread; Qt signals marshal mode changes to the view.
            enabled = response_code == "OK" and isinstance(payload, dict) and all(
                payload.get(key) is True
                for key in ("messagePush", "messageIdCursor", "explicitReadPosition"))
            session.chat_model.push_enabled = enabled
            session.chat_model.is_administrator = (
                response_code == "OK" and isinstance(payload, dict)
                and payload.get("isAdministrator") is True)
            if not enabled:
                print("Server does not support chat push or access was denied; using polling.")
            self.push_mode_changed.emit(session_id, enabled)
        elif response_code == "OK":
            if action == "GET_CREATED_ROOMS":
                session.chat_model.created_rooms = payload or []
            elif action == "GET_JOINED_ROOMS":
                session.chat_model.joined_rooms = payload or []
            elif action == "GET_ALL_ROOMS":
                session.chat_model.administrator_rooms = payload or []
            elif action == "GET_ROOM_MESSAGES_WITH_READ_POSITION":
                messages = payload.get("messages", []) if isinstance(payload, dict) else []
                last_read_message_id = payload.get("lastReadMessageId", 0) if isinstance(payload, dict) else 0
                if not isinstance(last_read_message_id, int) or isinstance(last_read_message_id, bool) or \
                        last_read_message_id < 0:
                    raise ValueError("Invalid chat read position")
                session.chat_model.set_last_read_message_id_for_room(room_key, last_read_message_id)
                session.chat_model.append_messages_for_room(room_key, messages)
                key = (session_id, room_key)
                self.__read_position_loaded.add(key)
                self.__history_cursors[key] = max(
                    self.__history_cursors.get(key, 0),
                    max((int(message["id"]) for message in messages), default=0))
            elif action == "GET_MESSAGES":
                session.chat_model.append_messages_for_room(room_key, payload or [])
            elif action == "GET_MESSAGES_AFTER_ID":
                session.chat_model.append_messages_for_room(room_key, payload or [])
                key = (session_id, room_key)
                self.__history_cursors[key] = max(
                    self.__history_cursors.get(key, 0),
                    max((int(message["id"]) for message in payload or []), default=0))
            elif action == "GET_ROOM_MEMBERS":
                session.chat_model.set_members_for_room(room_key, payload if isinstance(payload, list) else [])
            elif action in {"START_ROOM", "JOIN_ROOM", "LEAVE_ROOM", "DELETE_ROOM"}:
                if action == "START_ROOM":
                    if not isinstance(payload, dict) or not payload.get("id"):
                        self.action_completed.emit(
                            session_id, requested_action, room_key, "BAD_RESPONSE",
                            "Server did not return the new room ID. Update the server and refresh rooms.")
                        return
                    room_key = str(payload["id"])
                self.refresh_rooms(session_id)
            elif action == "SEND_MESSAGE":
                if session.chat_model.push_enabled is not True:
                    self.get_room_messages(session_id, room_key)
        elif response_code == "NOT_FOUND" and action in {"GET_CREATED_ROOMS", "GET_JOINED_ROOMS"}:
            if action == "GET_CREATED_ROOMS":
                session.chat_model.created_rooms = []
            else:
                session.chat_model.joined_rooms = []
        elif response_code in {"NOT_FOUND", "NOT_AUTHORIZED"} and action == "GET_ALL_ROOMS":
            session.chat_model.administrator_rooms = []
        elif response_code == "NOT_FOUND" and action == "GET_ROOM_MESSAGES_WITH_READ_POSITION":
            session.chat_model.set_messages_for_room(room_key, [])
        elif response_code in {"NOT_FOUND", "NOT_AUTHORIZED"} and action == "GET_ROOM_MEMBERS":
            session.chat_model.set_members_for_room(room_key, [])

        error_message = response_json.get("errorMessage", "")
        if not error_message and response_code not in {"", "OK", "NOT_FOUND"}:
            error_message = response_code
        self.action_completed.emit(session_id, requested_action, room_key, response_code, error_message)

    @staticmethod
    def __user_id(session: RemoteSession) -> int:
        try:
            user_id = int(session.user_id)
        except (TypeError, ValueError) as error:
            raise ValueError("Chat requires a numeric user ID for this server") from error
        if user_id <= 0:
            raise ValueError("Chat requires a positive numeric user ID for this server")
        return user_id

    def __user_id_for(self, session_id: str) -> int:
        session = SessionFactory.instance().get_session(session_id)
        if session is None:
            raise RuntimeError("Cannot send chat request for an inactive session")
        return self.__user_id(session)

    @staticmethod
    def __room_identity(room_key: str) -> dict:
        try:
            room_id = int(room_key)
        except (TypeError, ValueError) as error:
            raise ValueError("Select a room or enter its numeric Room ID, not its name") from error
        if room_id <= 0:
            raise ValueError("Room ID must be a positive number")
        return {"roomId": room_id}
