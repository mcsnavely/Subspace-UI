# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import json
from uuid import uuid4
from PyQt6.QtCore import QObject, QTimer, pyqtSignal, Qt

from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.services.messaging_service import MessagingService
from controller.services.network_service import NetworkService
from controller.services.session.remote_session import RemoteSession
from controller.services.session.session_factory import SessionFactory
from controller.data_transfer_objects.messaging_model_dto import TopicBuilder
from utils.utilities import decode_and_parse, decode_error_text

class MessagingController(QObject):
    read_tracking_error = pyqtSignal(str, str)
    read_confirmed = pyqtSignal(str, str)
    read_response_received = pyqtSignal(object)
    unread_refresh_requested = pyqtSignal(str)
    read_session_disconnected = pyqtSignal(str)
    poll_connection_changed = pyqtSignal(str)
    addressed_poll_completed = pyqtSignal(str, int)
    board_change_pushed = pyqtSignal(str, object)
    message_delete_error = pyqtSignal(str, str)

    """
    Initializes the MessagingController.  There is no need to also call register_session with the same network as the
    passed service object(s).  These will get the listeners by default.
    """
    def __init__(self, messaging_service: MessagingService, poll_interval_seconds=300):
        super().__init__()
        self.messaging_service = messaging_service
        self.__last_topic_id = {}
        self.__registered_read_sessions = set()
        self.__read_requests = {}
        self.__read_versions = {}
        if type(poll_interval_seconds) is not int or not 1 <= poll_interval_seconds <= 2147483:
            raise ValueError("Message poll interval must be between 1 and 2147483 seconds")
        self.__poll_interval_ms = poll_interval_seconds * 1000
        self.__poll_timers = {}
        self.__last_addressed_counts = {}
        self.read_response_received.connect(self.__apply_read_response, Qt.ConnectionType.QueuedConnection)
        self.unread_refresh_requested.connect(self.get_unread_message_ids, Qt.ConnectionType.QueuedConnection)
        self.read_session_disconnected.connect(self.__cancel_session_reads, Qt.ConnectionType.QueuedConnection)
        self.poll_connection_changed.connect(self.__update_poll_connection, Qt.ConnectionType.QueuedConnection)
        self.board_change_pushed.connect(self.__apply_board_change, Qt.ConnectionType.QueuedConnection)
        self.__register_listeners(messaging_service.network)  # add listeners to the default network connection

    def get_unread_message_ids(self, session_id):
        if any(pending[0] == session_id and pending[1] == "GET_UNREAD_MESSAGE_IDS"
               for pending in self.__read_requests.values()):
            return
        self.__send_read_request(session_id, "GET_UNREAD_MESSAGE_IDS", None)

    def mark_message_read(self, session_id, message_id):
        if any(pending[:3] == (session_id, "MARK_MESSAGE_READ", str(message_id))
               for pending in self.__read_requests.values()):
            return
        self.__send_read_request(session_id, "MARK_MESSAGE_READ", str(message_id))

    def poll_addressed_messages(self, session_id):
        session = SessionFactory.instance().get_session(session_id)
        if session is None or session.network_status_model.connected is not True or not session.user_id:
            return
        action = "GET_UNREAD_ADDRESSED_MESSAGE_IDS"
        if any(pending[0] == session_id and pending[1] == action
               for pending in self.__read_requests.values()):
            return
        self.__send_read_request(session_id, action, None)

    def __update_poll_connection(self, session_id):
        session = SessionFactory.instance().get_session(session_id)
        timer = self.__poll_timers.get(session_id)
        if timer is None:
            return
        if session is not None and session.network_status_model.connected is True and session.user_id:
            if not timer.isActive():
                timer.start(self.__poll_interval_ms)
        else:
            timer.stop()
            self.__cancel_session_reads(session_id)

    def stop_polling(self):
        for timer in self.__poll_timers.values():
            timer.stop()
        for session_id in list(self.__poll_timers):
            self.__cancel_session_reads(session_id)

    def __send_read_request(self, session_id, action, message_id):
        request_id = str(uuid4())
        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.timeout.connect(lambda: self.__read_timed_out(request_id))
        self.__read_requests[request_id] = (
            session_id, action, message_id, self.__read_versions.get(session_id, 0), timer)
        timer.start(10000)
        try:
            if action == "MARK_MESSAGE_READ":
                self.messaging_service.mark_message_read(session_id, request_id, message_id)
            elif action == "GET_UNREAD_ADDRESSED_MESSAGE_IDS":
                self.messaging_service.get_unread_addressed_message_ids(session_id, request_id)
            else:
                self.messaging_service.get_unread_message_ids(session_id, request_id)
        except (OSError, RuntimeError, ValueError) as error:
            self.__read_requests.pop(request_id)
            timer.stop()
            timer.deleteLater()
            self.read_tracking_error.emit(session_id, str(error))

    def __read_timed_out(self, request_id):
        pending = self.__read_requests.pop(request_id, None)
        if pending is not None:
            pending[4].deleteLater()
            self.read_tracking_error.emit(
                pending[0], "Timed out confirming message read state; restart or refresh to retry.")

    def __cancel_session_reads(self, session_id):
        for request_id, pending in list(self.__read_requests.items()):
            if pending[0] == session_id:
                self.__read_requests.pop(request_id)
                pending[4].stop()
                pending[4].deleteLater()
        self.__read_versions.pop(session_id, None)

    def __apply_read_response(self, response):
        pending = self.__read_requests.pop(response.get("requestId"), None)
        if pending is None:
            return
        session_id, action, message_id, version, timer = pending
        timer.stop()
        timer.deleteLater()
        session = SessionFactory.instance().get_session(session_id)
        if session is None:
            return
        if response.get("responseCode") != "OK":
            self.read_tracking_error.emit(session_id, response.get("errorMessage") or
                                          "Read tracking failed: " + response.get("responseCode", "BAD_RESPONSE"))
            return
        if action == "GET_UNREAD_ADDRESSED_MESSAGE_IDS":
            if session.network_status_model.connected is not True or version != self.__read_versions.get(session_id, 0):
                return
            try:
                ids = decode_and_parse(response.get("payload", ""))
                if not isinstance(ids, list) or any(type(entry) is not int or entry <= 0 for entry in ids) \
                        or len(set(ids)) != len(ids):
                    raise ValueError("Invalid addressed-message snapshot returned by server")
            except (ValueError, TypeError, UnicodeError) as error:
                self.read_tracking_error.emit(session_id, str(error))
                return
            count = len(ids)
            previous_count = self.__last_addressed_counts.get(session_id, 0)
            self.__last_addressed_counts[session_id] = count
            if count > previous_count:
                session.notification_model.show_addressed_message_alert(count)
            elif count == 0 and session.notification_model.temporary_alert is not None:
                session.notification_model.dismiss_temporary_alert()
            elif count < previous_count and session.notification_model.temporary_alert is not None:
                session.notification_model.show_addressed_message_alert(count, notify=False)
            self.addressed_poll_completed.emit(session_id, count)
            return
        if action == "MARK_MESSAGE_READ":
            self.__read_versions[session_id] = self.__read_versions.get(session_id, 0) + 1
            unread = session.messages_model.unread_by_topic
            if isinstance(unread, dict):
                session.messages_model.unread_by_topic = {
                    topic: [entry for entry in entries if str(entry) != message_id]
                    for topic, entries in unread.items()}
            self.read_confirmed.emit(session_id, message_id)
            self.get_unread_message_ids(session_id)
            return
        if version != self.__read_versions.get(session_id, 0):
            self.get_unread_message_ids(session_id)
            return
        try:
            unread = decode_and_parse(response.get("payload", ""))
            if not isinstance(unread, dict) or any(
                    not topic.isdigit() or int(topic) <= 0 or not isinstance(ids, list) or any(
                        type(entry) is not int or entry <= 0 for entry in ids)
                    for topic, ids in unread.items()):
                raise ValueError("Invalid unread-message snapshot returned by server")
        except (ValueError, TypeError, UnicodeError) as error:
            self.read_tracking_error.emit(session_id, str(error))
            return
        session.messages_model.unread_by_topic = unread

    def __receive_read_response(self, session_id, raw_response):
        try:
            response = json.loads(raw_response.decode("utf-8") if isinstance(raw_response, bytes)
                                  else raw_response)
            if not isinstance(response, dict):
                raise ValueError("Invalid read-tracking response")
        except (ValueError, TypeError, UnicodeError) as error:
            self.read_tracking_error.emit(session_id, str(error))
            return
        self.read_response_received.emit(response)

    def __register_listeners(self, network: NetworkService) -> None:
        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("responseCode", "OK")
            .having("targetAction", "GET_TOPICS")
            .build(),
            self.received_list_topics_response)
        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("responseCode", "OK")
            .having("targetAction", "ADD_TOPIC")
            .build(),
            self.topic_added)
        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("responseCode", "OK")
            .having("targetAction", "DELETE_TOPIC")
            .build(),
            self.topic_deleted)
        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("responseCode", "OK")
            .having("targetAction", "UPDATE_TOPIC")
            .build(),
            self.topic_updated)
        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("responseCode", "OK")
            .having("targetAction", "ADD_MESSAGE")
            .build(),
            self.message_added)
        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("responseCode", "OK")
            .having("targetAction", "UPDATE_MESSAGE")
            .build(),
            self.message_updated)
        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "DELETE_MESSAGE")
            .build(),
            self.message_deleted)
        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("responseCode", "OK")
            .having("targetAction", "GET_MESSAGES_BY_TOPIC")
            .build(),
            self.received_messages_by_topic)
        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("responseCode", "NOT_FOUND")
            .having("targetAction", "GET_MESSAGES_BY_TOPIC")
            .build(),
            self.received_messages_by_topic)
        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("responseCode", "OK")
            .having("targetAction", "GET_ALL_USERS")
            .build(),
            self.received_all_users)

    """
    Because multiple sessions use this controller, the controller cannot only listen to the session passed in its 
    initialization.  Each new session will need to call this method to add listeners to its network connection.
    """
    def register_session(self, session: RemoteSession) -> None:
        print("-=[ Adding welcome_controller listeners to session ", session.id, " ]=-")
        self.__register_listeners(session.network)
        self.get_all_topics(session.id)
        if session.id not in self.__registered_read_sessions:
            self.__registered_read_sessions.add(session.id)
            session.network_status_model.network_status_model_changed.connect(
                lambda _, session_id=session.id: self.poll_connection_changed.emit(session_id))
            timer = QTimer(self)
            timer.timeout.connect(lambda session_id=session.id: self.poll_addressed_messages(session_id))
            self.__poll_timers[session.id] = timer
            for action in ("GET_UNREAD_MESSAGE_IDS", "MARK_MESSAGE_READ", "GET_UNREAD_ADDRESSED_MESSAGE_IDS"):
                session.network.add_message_listener(
                    MessageMatcherBuilder(False).having("targetAction", action).build(),
                    lambda response, session_id=session.id:
                        self.__receive_read_response(session_id, response))
            session.network.add_message_listener(
                MessageMatcherBuilder(False).having("originator", "MessageBoardComponent")
                .having("targetAction", "MESSAGE_BOARD_CHANGED").having("processingKey", "no_reply").build(),
                lambda response, session_id=session.id: self.__received_board_change(session_id, response))
        self.__update_poll_connection(session.id)
        self.get_unread_message_ids(session.id)

    def get_topics_when_updated(self, resp):
        print("GET topics WHEN UPDATED controller")
        resp = resp.decode("utf-8")
        resp = json.loads(resp)
        self.get_all_topics(resp["requestId"])

    def get_all_topics(self, session_id: str) -> None:
        self.messaging_service.get_all_message_topics(session_id)

    def get_all_users(self, session_id: str) -> None:
        self.messaging_service.get_all_users(session_id)

    def add_topic(self, session_id: str, name: str) -> None:
        self.messaging_service.add_message_topic(session_id, name)

    def delete_topic(self, session_id: str, topic_id: str) -> None:
        self.messaging_service.remove_message_topic(session_id, topic_id)

    def update_topic(self, session_id: str, topic_id: str, name: str) -> None:
        self.messaging_service.update_message_topic(session_id, topic_id, name)

    def add_message(self, session_id: str, topic_id: str, author_user_id: str,
                    title: str, body: str, recipient_ids=None, is_private: bool = False,
                    thread_id=None) -> None:
        self.__last_topic_id[session_id] = str(topic_id)
        self.messaging_service.add_message(
            session_id, topic_id, author_user_id, title, body, recipient_ids or [], is_private=is_private,
            thread_id=thread_id)

    def update_message(self, session_id: str, topic_id: str, thread_id: str, message_id: str,
                        author_user_id: str, title: str, body: str, recipient_ids=None,
                        is_private: bool = False) -> None:
        self.__last_topic_id[session_id] = str(topic_id)
        self.messaging_service.update_message(
            session_id, topic_id, thread_id, message_id, author_user_id, title, body, recipient_ids or [],
            is_private=is_private)

    def delete_message(self, session_id: str, topic_id: str, message_id: str) -> None:
        self.__last_topic_id[session_id] = str(topic_id)
        self.messaging_service.delete_message(session_id, topic_id, message_id)

    def remove_message(self, session_id: str, topic_id: str, message_id: str) -> None:
        self.delete_message(session_id, topic_id, message_id)

    def get_messages_by_topic(self, session_id: str, topic_id: str) -> None:
        self.__last_topic_id[session_id] = str(topic_id)
        self.messaging_service.get_messages_by_topic(session_id, topic_id)

    def topic_added(self, resp) -> None:
        resp = resp.decode("utf-8") if isinstance(resp, bytes) else resp
        self.get_all_topics(json.loads(resp)["requestId"])

    def topic_deleted(self, resp) -> None:
        resp = resp.decode("utf-8") if isinstance(resp, bytes) else resp
        self.get_all_topics(json.loads(resp)["requestId"])

    def topic_updated(self, resp) -> None:
        resp = resp.decode("utf-8") if isinstance(resp, bytes) else resp
        self.get_all_topics(json.loads(resp)["requestId"])

    def message_added(self, resp) -> None:
        resp = resp.decode("utf-8") if isinstance(resp, bytes) else resp
        self.__refresh_messages_after_change(json.loads(resp)["requestId"])

    def message_updated(self, resp) -> None:
        resp = resp.decode("utf-8") if isinstance(resp, bytes) else resp
        self.__refresh_messages_after_change(json.loads(resp)["requestId"])

    def message_deleted(self, resp) -> None:
        resp = resp.decode("utf-8") if isinstance(resp, bytes) else resp
        response = json.loads(resp)
        session_id = response["requestId"]
        if response.get("responseCode") != "OK":
            error = response.get("errorMessage") or decode_error_text(response.get("payload")) \
                or response.get("responseCode") or "Request failed"
            print("Message removal failed for session", session_id, ":", error)
            self.message_delete_error.emit(session_id, error)
            return
        self.__refresh_messages_after_change(session_id)

    def __received_board_change(self, session_id: str, response) -> None:
        response = response.decode("utf-8") if isinstance(response, bytes) else response
        payload = decode_and_parse(json.loads(response).get("payload", ""))
        change_type = payload.get("changeType") if isinstance(payload, dict) else None
        topic_id = payload.get("topicId") if isinstance(payload, dict) else None
        valid_topic_id = isinstance(topic_id, int) and not isinstance(topic_id, bool) and topic_id > 0
        if change_type not in ("TOPICS", "MESSAGES") or (change_type == "MESSAGES" and not valid_topic_id):
            print("Ignoring invalid message board change push for session", session_id)
            return
        print("Message board change pushed for session", session_id, ":", change_type)
        self.board_change_pushed.emit(session_id, payload)

    def __apply_board_change(self, session_id: str, change: dict) -> None:
        if change["changeType"] == "MESSAGES":
            self.poll_addressed_messages(session_id)
            if self.__last_topic_id.get(session_id) == str(change["topicId"]):
                self.__refresh_messages_after_change(session_id)
                return
            self.get_unread_message_ids(session_id)
        self.get_all_topics(session_id)

    def __refresh_messages_after_change(self, session_id: str) -> None:
        self.unread_refresh_requested.emit(session_id)
        topic_id = self.__last_topic_id.get(session_id)
        if topic_id:
            self.get_messages_by_topic(session_id, topic_id)
        else:
            self.get_all_topics(session_id)


    def received_messages_by_topic(self, resp) -> None:
        resp = json.loads(resp.decode("utf-8") if isinstance(resp, bytes) else resp)
        session = SessionFactory.instance().get_session(resp["requestId"])
        session.messages_model.contents = ([] if resp.get("responseCode") == "NOT_FOUND"
                                           else decode_and_parse(resp["payload"]) or [])
        self.unread_refresh_requested.emit(resp["requestId"])

    def received_all_users(self, resp) -> None:
        resp = json.loads(resp.decode("utf-8") if isinstance(resp, bytes) else resp)
        session = SessionFactory.instance().get_session(resp["requestId"])
        if session is not None:
            session.users_model.contents = decode_and_parse(resp["payload"]) or []

    # This can be called from multiple sessions.  All models must be placed into each remote_session object.  When updated,
    # retrieve the session by id, and set the model.
    def received_list_topics_response(self, resp) -> None:
        resp = json.loads(resp)
        session_id = resp["requestId"]
        session = SessionFactory.instance().get_session(session_id)

        payload = decode_and_parse(resp["payload"])
        topics = []
        if payload is not None:
            print(f"payload length: {len(payload)}")
            for i in range(len(payload)):
                topic = ((TopicBuilder()
                    .with_id(str(payload[i]["id"]))
                    .with_name(payload[i]["name"])
                    .with_requires_role_id(payload[i]["requiresRoleId"]))
                    .build())
                topics.append(topic)
            session.topics_model.contents = topics
        else:
            session.topics_model.contents = []
        self.unread_refresh_requested.emit(resp["requestId"])
