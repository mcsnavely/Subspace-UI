import json

from controller.data_transfer_objects.remote_system_dto import SystemBuilder
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from model.remote_systems_model import RemoteSystemsModel
from utils.utilities import decode_and_parse


class ClientController:
    def __init__(self, client_service):
        self.__client_service = client_service
        self.__remote_systems_model = RemoteSystemsModel()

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

    @property
    def remote_systems_model(self) -> RemoteSystemsModel:
        return self.__remote_systems_model


