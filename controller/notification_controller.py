import base64
import json

from controller.data_transfer_objects.notification_model import NotificationBuilder
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.services.session.session_factory import SessionFactory
from utils.utilities import decode_and_parse, decode


class NotificationController:
    def __init__(self, notif_service):
        self.__notif_service = notif_service

        self.__notif_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "GET_NOTIFICATIONS_FOR_USER")
            .having("responseCode", "OK")
            .build(),
            self.received_notif_response)

        self.__notif_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "MARK_NOTIFICATION")
            .having("responseCode", "OK")
            .build(),
            self.refresh_notifications)

        self.__notif_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "DELETE_USER_NOTIFICATION")
            .having("responseCode", "OK")
            .build(),
            self.refresh_notifications)

    def refresh_notifications(self, resp):
        resp = resp.decode("utf-8")
        resp = json.loads(resp)
        self.request_notifications(resp["requestId"], "8")

    def received_notif_response(self, resp):
        resp = resp.decode("utf-8")
        resp = json.loads(resp)
        session_id = resp["requestId"]
        payload = resp["payload"]
        payload = decode_and_parse(payload)
        self.populate_notification_model(session_id, payload)

    def receive_events(self, session_id: str, events_dictionary):
        print("inside receive_events")
        data = events_dictionary["data"]
        print(f"received data {data}")
        data = decode_and_parse(data)
        print(f"decoded data: {data}")

        #data = json.loads(data)
        self.populate_notification_model(session_id, data)

    # TODO: convert into a mapper
    def populate_notification_model(self, session_id: str, data):
        notifications = []
        print(f"received data {data['notifications']}")
        print(f"received data has {len(data['notifications'])} notifications")
        for notif in data["notifications"]:
            print(f"notification: {notif}")
            n = NotificationBuilder()\
                .with_id(notif["id"])\
                .with_unread(notif["unread"])\
                .with_message(notif["message"])\
                .with_subject(notif["subject"])\
                .with_from_name(notif["fromUserId"])\
                .build()
            print(f"NOTIFICATION: {n}")
            notifications.append(n)
        print(f"populated notification model with {len(notifications)} notifications")
        SessionFactory.instance().get_session(session_id).notification_model.contents = notifications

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


