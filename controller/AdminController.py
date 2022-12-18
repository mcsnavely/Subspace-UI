import json

from controller.data_transfer_objects.system_properties import SystemPropertiesBuilder, SystemProperties
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from model.PluginsModel import PluginsModel
from model.PropertiesModel import PropertiesModel
from model.RolesModel import RolesModel
from model.SystemPropertiesModel import SystemPropertiesModel
from model.UsersModel import UsersModel


class AdminController:
    def __init__(self, prop_service):
        self.__prop_service = prop_service
        self.__system_props_model = SystemPropertiesModel()
        self.__properties_model = PropertiesModel()
        self.__plugins_model = PluginsModel()
        self.__users_model = UsersModel()
        self.__roles_model = RolesModel()

        self.__prop_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "system")
            .having("targetAction", "GET_GROUP_PROPERTIES")
            .build(),
            self.received_system_properties_response)

        self.__prop_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "properties")
            .having("targetAction", "GET_GROUP_PROPERTIES")
            .build(),
            self.received_properties_response)

    @staticmethod
    def find_value_in_properties(properties_list, property_name):
        for i in range(len(properties_list)):
            if properties_list[i]["Name"] == property_name:
                return properties_list[i]["Id"], properties_list[i]["Value"]
        return None

    @staticmethod
    def extract_system_property_model(payload) -> SystemProperties:
        builder = SystemPropertiesBuilder()
        return builder \
            .with_system_name(*AdminController.find_value_in_properties(payload["Properties"], "SystemName")) \
            .with_system_banner(*AdminController.find_value_in_properties(payload["Properties"], "SystemBanner")) \
            .with_system_information(*AdminController.find_value_in_properties(payload["Properties"], "SystemInfo")) \
            .with_description(*AdminController.find_value_in_properties(payload["Properties"], "SystemDescription")) \
            .with_owner_name(*AdminController.find_value_in_properties(payload["Properties"], "OwnerName")) \
            .with_owner_avatar(*AdminController.find_value_in_properties(payload["Properties"], "OwnerAvatar")) \
            .with_subspace_version(*AdminController.find_value_in_properties(payload["Properties"], "SubspaceVersion"))\
            .build()

    def get_system_properties(self):
        self.__prop_service.request_properties_by_group("system")

    def received_system_properties_response(self, resp):
        resp = json.loads(resp)
        payload = resp["payload"]
        self.__system_props_model.contents = AdminController.extract_system_property_model(payload)

    def update_system_properties(self, current_system_properties, new_system_properties) -> bool:
        return self.__prop_service.send_update_system_info(current_system_properties, new_system_properties)

    def get_properties(self):
        self.__prop_service.request_properties_by_group("properties")

    def received_properties_response(self, resp):
        resp = json.loads(resp)
        payload = resp["payload"]
        if len(payload["Properties"]) > 0:
            self.__properties_model.contents = payload["Properties"]
        else:
            self.__properties_model.contents = []

    def add_property(self, name, value):
        self.__prop_service.send_add_property(name, value)

    def update_property(self, id, name, value):
        self.__prop_service.send_update_property(id, name, value)

    def delete_property(self, name):
        self.__prop_service.send_delete_property(name)

    @property
    def system_props_model(self) -> SystemPropertiesModel:
        return self.__system_props_model

    @property
    def properties_model(self) -> PropertiesModel:
        return self.__properties_model

    @property
    def plugins_model(self) -> PluginsModel:
        return self.__plugins_model

    @property
    def users_model(self) -> UsersModel:
        return self.__users_model

    @property
    def roles_model(self) -> RolesModel:
        return self.__roles_model
