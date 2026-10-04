import json

from controller.services.messaging.MessageCreator import MessageCreator
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.services.session.session_factory import SessionFactory
from model.system_status_model import SystemStatusModel
from utils.utilities import decode_and_parse


class MainController:

    def __init__(self, local_session):
        self.__local_session = local_session
        self.__system_status_model = SystemStatusModel()
        self.__local_session.network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "system_status")
            .having("targetAction", "GET_SYSTEM_STATUS")
            .having("responseCode", "OK")
            .build(),
            self.received_system_status)

    def connect_to_subspace(self):
        self.__local_session.connect()

    def request_system_status(self):
        message = MessageCreator.create_socket_message(
            "system_status", "AdminComponent", "GET_SYSTEM_STATUS", "")
        self.__local_session.network.send_bytes(message)

    def received_system_status(self, response):
        response = json.loads(response)
        self.__system_status_model.contents = decode_and_parse(response["payload"])

    def shutdown(self):
        try:
            self.__local_session.network.send_bytes(MessageCreator.get_shutdown_message())
        finally:
            SessionFactory.instance().destroy()

    @property
    def network_status_model(self):
        return self.__local_session.network_status_model

    @property
    def system_status_model(self):
        return self.__system_status_model

