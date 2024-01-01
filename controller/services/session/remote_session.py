import json
from uuid import uuid1

from PyQt5.QtCore import pyqtSignal, QObject

from controller.services.messaging.MessageCreator import MessageCreator
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.services.messaging.Protocol import Protocol
from controller.services.network_service import NetworkService
from model.available_services_model import AvailableServicesModel
from model.network_status_model import NetworkStatusModel
from utils.utilities import decode


class RemoteSession(QObject):

    remote_system_connected = pyqtSignal()  # notifies listeners of a new remote system connection initiated by this UI.

    def __init__(self, address, port, user_id, user_name, password, use_encryption, message_container):
        super().__init__()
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

        self.__network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "GET_AVAILABLE_SERVICES")
            .having("responseCode", 0)
            .build(),
            self.process_get_available_services_results)

    def connect(self):
        self.__network.connect(self.__address, self.__port)
        self.__network.login(self.id, user_id=self.__user_id, user_name=self.__user_name, password=self.__password)

    def received_logon_response(self, resp):
        resp = json.loads(resp)
        if resp["responseCode"] == 0:
            self.__network_status_model.connected = True

            # retrieve the services provided to the user by the remote system...
            self.get_available_services()
            self.remote_system_connected.emit()
        else:
            print("Unable to connect to " + self.__address + ":" + str(self.__port) + " -- response code is " + str(resp["responseCode"]))

    def get_available_services(self):
        get_available_services_message = MessageCreator.create_get_available_services_message(self.id, self.__user_id)
        self.__network.send_bytes(get_available_services_message)

    def process_get_available_services_results(self, resp):
        print("\n--== RECEIVED AVAILABLE SERVICES RESULTS ==--\n")
        print("Response: "+resp.decode("utf-8"))
        resp_json = json.loads(resp)
#        __session_id = resp_json["requestId"]

        payload_element = decode(resp_json["payload"])
        print("Payload Element: "+payload_element)
        payload = json.loads(payload_element)
        print(payload)

        self.available_services_model.contents = payload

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

