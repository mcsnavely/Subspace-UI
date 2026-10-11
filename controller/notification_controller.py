import base64
import json

from controller.data_transfer_objects.notification_model import NotificationBuilder
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.services.session.session_factory import SessionFactory
from utils.utilities import decode_and_parse, decode


class NotificationController:
    def __init__(self, notif_service):
        self.__notif_service = notif_service
        self.__registered_sessions = set()
        self.__register_listeners(notif_service.network)

    def __register_listeners(self, network):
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
        print("inside receive_events")
        data = events_dictionary["data"]
        print(f"received data {data}")
        data = decode_and_parse(data)
        print(f"decoded data: {data}")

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
        self.__notif_service.send_access_notification_reviewed(session_id, notif_id, first_name, last_name, email, is_approved)

    # TODO: the model can only hold a single model.  but this can be called from multiple sessions.
    # TODO: move all models into the remote_session object.  When updated, retrieve the session by id, and set the model.

    # @property
    # def notification_model(self) -> NotificationModel:
    #     return self.__notification_model
