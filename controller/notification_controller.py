import json

from controller.data_transfer_objects.notification_model import NotificationBuilder
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from model.notification_model import NotificationModel
from utils.utilities import decode_and_parse


class NotificationController:
    def __init__(self, notif_service):
        self.__notif_service = notif_service
        self.__notification_model = NotificationModel()

        self.__notif_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "GET_NOTIFICATIONS_FOR_USER")
            .having("responseCode", 0)
            .build(),
            self.received_notif_response)

        self.__notif_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "MARK_NOTIFICATIONS")
            .having("responseCode", 0)
            .build(),
            self.refresh_notifications)

        self.__notif_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "DELETE_USER_NOTIFICATION")
            .having("responseCode", 0)
            .build(),
            self.refresh_notifications)

        # self.__notif_service.add_message_listener(
        #     MessageMatcherBuilder(False)
        #     .having("targetAction", "REGISTRATION_REJECTED")
        #     .having("responseCode", 0)
        #     .build(),
        #     self.refresh_notifications)
        #
        # self.__notif_service.add_message_listener(
        #     MessageMatcherBuilder(False)
        #     .having("targetAction", "REGISTRATION_ACCEPTED")
        #     .having("responseCode", 0)
        #     .build(),
        #     self.refresh_notifications)

    def refresh_notifications(self, resp):
        self.request_notifications("8")

    def received_notif_response(self, resp):
        resp = resp.decode("utf-8")
        resp = json.loads(resp)
        payload = resp["payload"]
        payload = decode_and_parse(payload)
        self.populate_notification_model(payload)

    def receive_events(self, events_dictionary):
        data = events_dictionary["Data"]
        data = json.loads(data)
        self.populate_notification_model(data)

    # TODO: convert into a mapper
    def populate_notification_model(self, data):
        notifications = []
        for notif in data:
            n = NotificationBuilder()\
                .with_id(notif["Id"])\
                .with_unread(notif["Unread"])\
                .with_message(notif["Message"])\
                .with_subject(notif["Subject"])\
                .with_from_name(notif["FromName"])\
                .build()
            notifications.append(n)
        self.__notification_model.contents = notifications

    def request_notifications(self, user_id):
        self.__notif_service.send_request_notifications(user_id)

    def delete_notifications(self, notif_id, user_id):
        self.__notif_service.send_delete_notifications(notif_id, user_id)

    def mark_notification(self, notif_id, to_user_id, unread):
        self.__notif_service.send_mark_notification(notif_id, to_user_id, unread)

    def access_notification_reviewed(self, notif_id, first_name, last_name, email, is_approved):
        self.__notif_service.send_access_notification_reviewed(notif_id, first_name, last_name, email, is_approved)

    @property
    def notification_model(self) -> NotificationModel:
        return self.__notification_model


