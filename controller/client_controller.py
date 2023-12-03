import json

from controller.data_transfer_objects.remote_system_dto import SystemBuilder
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.services.session.remote_session import RemoteSession
from model.remote_systems_model import RemoteSystemsModel
from model.system_search_model import SystemSearchModel
from utils.utilities import decode_and_parse, decode


class ClientController:
    def __init__(self, client_service, use_encryption, message_container):
        self.__client_service = client_service
        self.__use_encryption = use_encryption
        self.__message_container = message_container
        self.__sessions = dict()

        self.__remote_systems_model = RemoteSystemsModel()
        self.__search_model = SystemSearchModel()

        self.__client_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "GET_AVAILABLE_SERVICES")
            .having("responseCode", 0)
            .build(),
            self.process_get_available_services_results)

        self.__client_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "get_all_systems")
            .having("targetAction", "GET_ALL_ENTRIES")
            .build(),
            self.received_all_remote_systems)

        self.__client_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "add_system")
            .having("targetAction", "ADD_ENTRY")
            .having("responseCode", 0)
            .build(),
            self.refresh_all_remote_systems)

        self.__client_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "delete_system")
            .having("targetAction", "REMOVE_ENTRY")
            .having("responseCode", 0)
            .build(),
            self.refresh_all_remote_systems)

        self.__client_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "update_system")
            .having("targetAction", "UPDATE_ENTRY")
            .having("responseCode", 0)
            .build(),
            self.refresh_all_remote_systems)

        self.__client_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "system_search")
            .having("targetAction", "FIND_USER")
            .having("responseCode", 0)
            .build(),
            self.process_search_results)

        self.__client_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "system_search")   # needs to have a unique req id when sent, but will come back with original request id
            .having("targetAction", "FIND_USER_RESPONSE")
            .having("responseCode", 0)
            .build(),
            self.process_updated_search_results)

    def connect_to_remote(self, address, port, user_id, user_name, password) -> str:
        # new connection creates a new remote session
        session = RemoteSession(address, port, user_id, user_name, password, self.__use_encryption, self.__message_container)
        self.__sessions[session.id] = session
        session.connect()
        return session.id

    def get_available_services(self, session_id, user_id):
        self.__client_service.request_available_services(session_id, user_id)

    def get_all_remote_systems(self):
        self.__client_service.request_all_remote_systems()

    def refresh_all_remote_systems(self, resp):
        self.__client_service.request_all_remote_systems()

    def received_all_remote_systems(self, resp):
        print("\n--== RECEIVED ALL REMOTE SYSTEMS ==--\n")
        resp_json = json.loads(resp)
        payload = decode_and_parse(resp_json["payload"])
        systems = {}
        print(payload)

        if payload is not None:
            for i in range(len(payload)):
                system = SystemBuilder() \
                    .with_id(str(payload[i]["AddressBookId"])) \
                    .with_name(payload[i]["SystemName"]) \
                    .with_ip_address(payload[i]["IpAddress"]) \
                    .with_remote_login_id(str(payload[i]["RemoteLoginId"])) \
                    .with_user_id(payload[i]["UserId"]) \
                    .with_user_name(payload[i]["UserName"]) \
                    .with_password(payload[i]["Password"]) \
                    .build()

                systems[system.AddressBookId] = system
            self.__remote_systems_model.contents = systems

    def add_remote_system(self, new_system):
        self.__client_service.add_new_remote_system(new_system)

    def delete_remote_system(self, _id):
        self.__client_service.delete_remote_system(_id)

    def update_remote_system(self, updated_system):
        self.__client_service.update_remote_system(updated_system)

    def send_search_request(self, search_string):
        self.__client_service.send_search_request(search_string)

    def process_get_available_services_results(self, resp):
        print("\n--== RECEIVED AVAILABLE SERVICES RESULTS ==--\n")
        print("Response: "+resp.decode("utf-8"))
        resp_json = json.loads(resp)
        session_id = resp_json["requestId"]

        payload_element = decode(resp_json["payload"])
        print("Payload Element: "+payload_element)
        payload = json.loads(payload_element)
        print(payload)

        self.__sessions[session_id].available_services_model.contents = payload

    def process_updated_search_results(self, resp):
        print("\n--== RECEIVED UPDATED SEARCH RESULTS ==--\n")
        print("Response: "+resp.decode("utf-8"))
        self.process_search_results_common(resp, False)

    def process_search_results(self, resp):
        print("\n--== RECEIVED SEARCH RESULTS ==--\n")
        print("Response: "+resp.decode("utf-8"))
        self.process_search_results_common(resp, True)

    def process_search_results_common(self, resp, is_final):
        resp_json = json.loads(resp)

        payload_element = decode(resp_json["payload"])
        print("Payload Element: "+payload_element)

        payload = json.loads(payload_element)
        results = []
        print(payload)

        self.__search_model.is_final_result_set = is_final
        if payload is not None:
            if payload is not None:
                results.append(payload)
            self.__search_model.contents = results

    def update_search_results(self):
        self.__client_service.get_updated_search_results()

    @property
    def remote_systems_model(self) -> RemoteSystemsModel:
        return self.__remote_systems_model

    @property
    def search_model(self) -> SystemSearchModel:
        return self.__search_model

