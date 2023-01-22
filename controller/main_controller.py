import json

from controller.services.messaging.MessageCreator import MessageCreator
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from model.network_status_model import NetworkStatusModel


class MainController:

    def __init__(self, network):
        self.__network = network
        self.__network.add_message_listener(
            MessageMatcherBuilder(False).having("targetAction", "LOGON").build(), self.received_logon_response)
        self.__network_status_model = NetworkStatusModel()

    def connect_to_subspace(self, address, port):
        self.__network.connect(address, port)
        self.__network.login()

    def received_logon_response(self, resp):
        resp = json.loads(resp)
        if resp["responseCode"] == 0:
            self.__network_status_model.connected = True
        else:
            print("Unable to connect to SubSpace -- response code is " + str(resp["responseCode"]))

    def shutdown(self):
        try:
            self.__network.send_bytes(MessageCreator.get_shutdown_message())
        finally:
            self.__network_status_model.connected = False
            self.__network.close()

    @property
    def network_status_model(self):
        return self.__network_status_model

