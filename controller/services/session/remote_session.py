import json
from uuid import uuid1

from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.services.messaging.Protocol import Protocol
from controller.services.network_service import NetworkService
from model.available_services_model import AvailableServicesModel
from model.network_status_model import NetworkStatusModel


class RemoteSession:

    def __init__(self, address, port, user_id, user_name, password, use_encryption, message_container):
        self.__id = uuid1()
        self.__address = address
        self.__port = int(port)
        self.__user_id = user_id
        self.__user_name = user_name
        self.__password = password

        self.__network = NetworkService(Protocol(use_encryption=use_encryption, message_container=message_container))

        self.__network_status_model = NetworkStatusModel()
        self.__available_services_model = AvailableServicesModel()

        self.__network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "LOGON")
            .build(), self.received_logon_response)

    def connect(self):
        self.__network.connect(self.__address, self.__port)
        self.__network.login(self.id, user_id=self.__user_id, user_name=self.__user_name, password=self.__password)

    def received_logon_response(self, resp):
        resp = json.loads(resp)
        if resp["responseCode"] == 0:
            self.__network_status_model.connected = True
        else:
            print("Unable to connect to " + self.__address + ":" + str(self.__port) + " -- response code is " + str(resp["responseCode"]))

    def disconnect(self):
        self.__network_status_model.connected = False
        self.__network.close()

    @property
    def id(self) -> str:
        return str(self.__id)

    @property
    def network_status_model(self) -> NetworkStatusModel:
        return self.__network_status_model

    @property
    def network(self) -> NetworkService:
        return self.__network

    @property
    def available_services_model(self) -> AvailableServicesModel:
        return self.__available_services_model

