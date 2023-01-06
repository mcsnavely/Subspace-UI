from controller.services.messaging.MessageMatcher import MessageMatcherBuilder


class NotificationController:
    def __init__(self, notif_service):
        self.__notif_service = notif_service

        # self.__notif_service.add_message_listener(
        #     MessageMatcherBuilder(False)
        #     .having("requestId", "system")
        #     .having("targetAction", "GET_GROUP_PROPERTIES")
        #     .build(),
        #     self.received_new_notification_event)
