# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json
from uuid import uuid4

from PyQt6.QtCore import QObject, pyqtSignal

from controller.data_transfer_objects.notification_model import NotificationBuilder
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.services.session.session_factory import SessionFactory
from utils.utilities import decode_and_parse, decode


class NotificationController(QObject):
    compose_completed = pyqtSignal(str, str, str, object, str)
    access_review_completed = pyqtSignal(str, str, bool, str)

    def __init__(self, notif_service):
        super().__init__()
        self.__notif_service = notif_service
        self.__registered_sessions = set()
        self.__compose_sessions = set()
        self.__compose_requests = {}
        self.__access_review_requests = {}
        self.__register_listeners(notif_service.network)

    def __register_compose_session(self, session_id):
        session = SessionFactory.instance().get_session(session_id)
        if session is None:
            raise RuntimeError("Cannot compose a notification for an inactive session")
        if session_id not in self.__compose_sessions:
            self.__compose_sessions.add(session_id)
            for action in ("CREATE_NOTIFICATION", "GET_ALL_USERS_WITH_STATUS"):
                session.network.add_message_listener(
                    MessageMatcherBuilder(False).having("targetAction", action).build(),
                    self.received_compose_response)

    def request_recipients(self, session_id, request_id):
        self.__register_compose_session(session_id)
        self.__compose_requests[request_id] = (session_id, "GET_ALL_USERS_WITH_STATUS")
        try:
            self.__notif_service.request_recipients(session_id, request_id)
        except (OSError, RuntimeError, ValueError):
            self.__compose_requests.pop(request_id, None)
            raise

    def send_notification(self, session_id, request_id, recipients, subject, message):
        self.__register_compose_session(session_id)
        if not recipients or any(type(user_id) is not int or user_id <= 0 for user_id in recipients):
            raise ValueError("Select at least one recipient")
        if not subject.strip() or not message.strip():
            raise ValueError("Subject and message are required")
        self.__compose_requests[request_id] = (session_id, "CREATE_NOTIFICATION")
        try:
            self.__notif_service.send_notification(
                session_id, request_id, list(dict.fromkeys(recipients)), subject, message)
        except (OSError, RuntimeError, ValueError):
            self.__compose_requests.pop(request_id, None)
            raise

    def cancel_compose_request(self, request_id):
        self.__compose_requests.pop(request_id, None)

    def received_compose_response(self, response):
        response = json.loads(response)
        request_id = response.get("requestId")
        pending = self.__compose_requests.pop(request_id, None)
        if pending is None:
            return
        session_id, action = pending
        code = response.get("responseCode", "")
        payload = None
        error = response.get("errorMessage") or ""
        try:
            if response.get("payload"):
                if response.get("payloadType") in (2, "TEXT"):
                    payload = decode(response["payload"])
                else:
                    payload = decode_and_parse(response["payload"])
            if code == "OK" and action == "GET_ALL_USERS_WITH_STATUS":
                if not isinstance(payload, list) or any(
                        not isinstance(user, dict) or type(user.get("id")) is not int
                        or user["id"] <= 0 or not isinstance(user.get("username"), str)
                        or user.get("status") not in {"ONLINE", "OFFLINE"} for user in payload):
                    raise ValueError("Invalid recipient list returned by server")
        except (ValueError, TypeError, KeyError, UnicodeError) as exception:
            code, error = "BAD_RESPONSE", str(exception)
        if code != "OK" and not error:
            if isinstance(payload, list):
                error = "; ".join(map(str, payload))
            else:
                error = payload if isinstance(payload, str) else code or "Request failed"
        self.compose_completed.emit(session_id, request_id, code, payload, error)

    def __register_listeners(self, network):
        for action in ("REGISTRATION_ACCEPTED", "REGISTRATION_REJECTED"):
            network.add_message_listener(
                MessageMatcherBuilder(False).having("targetAction", action).build(),
                self.received_access_review_response)
        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "GET_NOTIFICATIONS_FOR_USER")
            .build(),
            self.received_notif_response)

        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "MARK_NOTIFICATION")
            .having("responseCode", "OK")
            .build(),
            self.refresh_notifications)

        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "DELETE_USER_NOTIFICATION")
            .having("responseCode", "OK")
            .build(),
            self.refresh_notifications)

    def register_session(self, session):
        if session.id in self.__registered_sessions:
            return
        self.__registered_sessions.add(session.id)
        network = session.network
        for action in ("REGISTRATION_ACCEPTED", "REGISTRATION_REJECTED"):
            network.add_message_listener(
                MessageMatcherBuilder(False).having("targetAction", action).build(),
                self.received_access_review_response)
        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "GET_NOTIFICATIONS_FOR_USER")
            .build(),
            self.received_notif_response)
        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "MARK_NOTIFICATION")
            .having("responseCode", "OK")
            .build(),
            self.refresh_notifications)
        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("processingKey", "no_reply")
            .having("originator", "EventComponent")
            .having("targetAction", "send")
            .build(),
            lambda resp: self.received_session_event(session.id, resp))
        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "DELETE_USER_NOTIFICATION")
            .having("responseCode", "OK")
            .build(),
            self.refresh_notifications)

    def received_session_event(self, session_id: str, resp) -> None:
        event_response = json.loads(resp.decode("utf-8"))
        event = decode_and_parse(event_response["payload"])
        if event.get("eventType") == "NOTIFICATIONS":
            self.receive_events(session_id, event)

    def refresh_notifications(self, resp):
        resp = resp.decode("utf-8")
        resp = json.loads(resp)
        session = SessionFactory.instance().get_session(resp["requestId"])
        if session is not None:
            self.request_notifications(resp["requestId"], session.user_id)

    def received_notif_response(self, resp):
        resp = resp.decode("utf-8")
        resp = json.loads(resp)
        session_id = resp["requestId"]
        payload = resp["payload"]
        payload = decode_and_parse(payload)
        if resp.get("responseCode") == "NOT_FOUND":
            self.populate_notification_model(session_id, {"notifications": []})
        else:
            self.populate_notification_model(session_id, payload)

    def receive_events(self, session_id: str, events_dictionary):
        data = events_dictionary["data"]
        data = decode_and_parse(data)

        #data = json.loads(data)
        self.populate_notification_model(session_id, data)
        if data.get("notifications"):
            session = SessionFactory.instance().get_session(session_id)
            if session is not None:
                session.notification_model.new_notifications_received.emit()

    # TODO: convert into a mapper
    def populate_notification_model(self, session_id: str, data):
        session = SessionFactory.instance().get_session(session_id)
        if session is None:
            return
        notifications = []
        for notif in data.get("notifications", []):
            n = NotificationBuilder()\
                .with_id(notif["id"])\
                .with_unread(notif["unread"])\
                .with_message(notif["message"])\
                .with_subject(notif["subject"])\
                .with_from_name(notif["fromUserId"])\
                .build()
            notifications.append(n)
        session.notification_model.contents = notifications

    def request_notifications(self, session_id: str, user_id: str) -> None:
        self.__notif_service.send_request_notifications(session_id, user_id)

    def delete_notifications(self, session_id: str, notif_id, user_id: str):
        self.__notif_service.send_delete_notifications(session_id, notif_id, user_id)

    def mark_notification(self, session_id: str, notif_id, to_user_id, unread):
        self.__notif_service.send_mark_notification(session_id, notif_id, to_user_id, unread)

    def access_notification_reviewed(self, session_id, notif_id, first_name, last_name, email, is_approved):
        request_id = str(uuid4())
        self.__access_review_requests[request_id] = (session_id, str(notif_id))
        try:
            self.__notif_service.send_access_notification_reviewed(
                session_id, notif_id, first_name, last_name, email, is_approved, request_id)
        except (OSError, RuntimeError, ValueError):
            self.__access_review_requests.pop(request_id, None)
            raise

    def received_access_review_response(self, response):
        response = json.loads(response)
        pending = self.__access_review_requests.pop(response.get("requestId"), None)
        if pending is None:
            return
        success = response.get("responseCode") == "OK"
        error = "" if success else (response.get("errorMessage") or decode(response.get("payload"))
                                     or response.get("responseCode", "Request failed"))
        self.access_review_completed.emit(*pending, success, error)

    # TODO: the model can only hold a single model.  but this can be called from multiple sessions.
    # TODO: move all models into the remote_session object.  When updated, retrieve the session by id, and set the model.

    # @property
    # def notification_model(self) -> NotificationModel:
    #     return self.__notification_model
