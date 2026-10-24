import json

from controller.services.messaging.MessageCreator import MessageCreator
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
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
        try:
            self.__local_session.network.send_bytes(message)
        except OSError as error:
            print("System status refresh failed; restart the UI to reconnect: {}".format(error))
            self.__local_session.network_status_model.connected = False

    def received_system_status(self, response):
        response = json.loads(response)
        self.__system_status_model.contents = decode_and_parse(response["payload"])

    @property
    def network_status_model(self):
        return self.__local_session.network_status_model

    @property
    def system_status_model(self):
        return self.__system_status_model
