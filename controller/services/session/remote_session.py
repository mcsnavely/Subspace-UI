import json
import logging
import threading
import time
from uuid import uuid4

from PyQt5.QtCore import pyqtSignal, QObject

from controller.services.messaging.MessageCreator import MessageCreator
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.services.messaging.Protocol import Protocol
from controller.services.network_service import NetworkService
from model.available_services_model import AvailableServicesModel
from model.chat_model import ChatModel
from model.network_status_model import NetworkStatusModel
from model.notification_model import NotificationModel
from model.messages_model import MessagesModel
from model.registration_form_model import RegistrationFormModel
from model.topics_model import TopicsModel
from model.users_model import UsersModel
from model.welcome_asset_model import WelcomeAssetModel
from model.welcome_placeholder_model import WelcomePlaceholderModel
from utils.utilities import decode, decode_and_parse, decode_error_text


logger = logging.getLogger(__name__)

# Servers only list services for logged-on users, so guest (no password) sessions
# are limited to what an unregistered visitor needs: the welcome page and the access request form.
GUEST_SERVICES = {"availableServices": [
    {"componentName": component, "targetAction": action}
    for component, action in (
        ("WelcomeComponent", "GET_ALL_WELCOME_ENTRIES"),
        ("AdminComponent", "REQUEST_REGISTRATION_FORM"),
        ("AdminComponent", "PROCESS_REGISTRATION_FORM"),
    )
]}


class RemoteSession(QObject):

    remote_system_connected = pyqtSignal()  # notifies listeners of a new remote system connection initiated by this UI.
    remote_system_connection_failed = pyqtSignal(str)

    def __init__(self, address, port, user_id, user_name, password, use_encryption, message_container):
        super().__init__()
        self.__id = uuid4()
        self.__address = address
        self.__port = int(port)
        self.__user_id = user_id
        self.__user_name = user_name
        self.__password = password

        self.__network = NetworkService(Protocol(use_encryption=use_encryption, message_container=message_container))

        self.__network_status_model = NetworkStatusModel()
        self.__available_services_model = AvailableServicesModel()
        self.__chat_model = ChatModel()
        self.__welcome_model = WelcomeAssetModel()
        self.__welcome_template_model = WelcomeAssetModel()
        self.__welcome_placeholder_model = WelcomePlaceholderModel()
        self.__notification_model = NotificationModel()
        self.__messages_model = MessagesModel()
        self.__registration_form_model = RegistrationFormModel()
        self.__topics_model = TopicsModel()
        self.__users_model = UsersModel()

        self.__network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "GET_AVAILABLE_SERVICES")
            .having("responseCode", "OK")
            .build(),
            self.process_get_available_services_results)

        self.__network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "LOGON")
            .build(), self.received_logon_response)

    def connect(self):
        self.__network.connect(self.__address, self.__port)

        # skip logon if no password; guests get the fixed guest services and are set to connected.
        if self.__password is None or len(self.__password) == 0:
            logger.info("Connecting to %s:%s as a guest; limiting services to welcome and access requests",
                        self.__address, self.__port)

            self.__network_status_model.connected = True
            self.available_services_model.contents = GUEST_SERVICES
            threading.Thread(target=self.delayed_connection_emit).start()

        else:
            self.__network.login(self.id, user_id=self.__user_id, user_name=self.__user_name, password=self.__password)

    def delayed_connection_emit(self):
        time.sleep(1)
        self.remote_system_connected.emit()

    def received_logon_response(self, resp):
        resp = json.loads(resp)
        if resp["responseCode"] == "OK":
            self.__network_status_model.connected = True

            # retrieve the services provided to the user by the remote system...
            self.get_available_services()
            self.remote_system_connected.emit()
        else:
            error_message = "Unable to connect to {0}:{1} -- response code is {2}".format(
                self.__address, self.__port, resp["responseCode"])
            reason = resp.get("errorMessage") or decode_error_text(resp.get("payload"))
            if reason:
                error_message += "\n" + reason
            self.remote_system_connection_failed.emit(error_message)

    def get_available_services(self):
        get_available_services_message = MessageCreator.create_get_available_services_message(self.id, self.__user_id)
        self.__network.send_bytes(get_available_services_message)

    def process_get_available_services_results(self, resp):
        resp_json = json.loads(resp)

        # payload_element = decode(resp_json["payload"])
        # print("Payload Element: "+payload_element)
        # payload = json.loads(payload_element)
        # print(payload)

        payload = decode_and_parse(resp_json["payload"])

        self.available_services_model.contents = payload

    def disconnect(self):
        self.__network_status_model.connected = False
        self.__network.close()
        self.clear_all_data()

    def clear_all_data(self):
        self.__available_services_model.contents = {}
        self.__chat_model.clear()
        self.__welcome_model.contents = []
        self.__welcome_template_model.contents = []
        self.__welcome_placeholder_model.clear()
        self.__notification_model.contents = []
        self.__notification_model.dismiss_temporary_alert()
        self.__messages_model.contents = {}
        self.__messages_model.unread_by_topic = None
        self.__registration_form_model.contents = {}
        self.__topics_model.contents = {}
        self.__users_model.contents = None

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
    def port(self) -> int:
        return self.__port

    @property
    def address(self) -> str:
        return self.__address

    @property
    def user_id(self) -> str:
        return self.__user_id

    @property
    def available_services_model(self) -> AvailableServicesModel:
        return self.__available_services_model

    @property
    def chat_model(self) -> ChatModel:
        return self.__chat_model

    @property
    def welcome_asset_model(self) -> WelcomeAssetModel:
        return self.__welcome_model

    @property
    def welcome_template_model(self) -> WelcomeAssetModel:
        """Raw (unsubstituted) welcome entries, used only by the welcome editor."""
        return self.__welcome_template_model

    @property
    def welcome_placeholder_model(self) -> WelcomePlaceholderModel:
        return self.__welcome_placeholder_model

    @property
    def notification_model(self) -> NotificationModel:
        return self.__notification_model

    @property
    def messages_model(self) -> MessagesModel:
        return self.__messages_model

    @property
    def registration_form_model(self) -> RegistrationFormModel:
        return self.__registration_form_model

    @property
    def topics_model(self) -> TopicsModel:
        return self.__topics_model

    @property
    def users_model(self) -> UsersModel:
        return self.__users_model

    