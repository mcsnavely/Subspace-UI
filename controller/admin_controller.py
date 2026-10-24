import base64
import json

from PyQt5.QtCore import QObject, pyqtSignal

from controller.data_transfer_objects.plugin_model import PluginBuilder
from controller.data_transfer_objects.system_properties import SystemPropertiesBuilder, SystemProperties
from controller.data_transfer_objects.user_model import UserBuilder
from controller.data_transfer_objects.user_role_model import RoleBuilder
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.services.properties_service import PropertiesService
from model.plugins_model import PluginsModel
from model.properties_model import PropertiesModel
from model.roles_model import RolesModel
from model.system_properties_model import SystemPropertiesModel
from model.users_model import UsersModel
from utils.utilities import decode, decode_and_parse


class AdminController(QObject):
    role_field_mappings_response = pyqtSignal(str, str, bool, object)
    system_properties_save_completed = pyqtSignal(bool, str)

    def __init__(self, prop_service: PropertiesService):
        super().__init__()
        self.__prop_service = prop_service
        self.__system_props_model = SystemPropertiesModel()
        self.__properties_model = PropertiesModel()
        self.__plugins_model = PluginsModel()
        self.__users_model = UsersModel()
        self.__roles_model = RolesModel()

        for action in ("GET_ALL_ROLE_FIELD_MAPPINGS", "CREATE_ROLE_FIELD_MAPPINGS",
                       "UPDATE_ROLE_FIELD_MAPPINGS", "DELETE_ROLE_FIELD_MAPPINGS"):
            self.__prop_service.add_message_listener(
                MessageMatcherBuilder(False).having("targetAction", action).build(),
                self.received_role_field_mappings_response)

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

        self.__prop_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "plugins")
            .having("targetAction", "GET_GROUP_PROPERTIES")
            .build(),
            self.received_plugins_response)

        self.__prop_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "users")
            .having("targetAction", "GET_GROUP_PROPERTIES")
            .build(),
            self.received_users_response)

        self.__prop_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "roles")
            .having("targetAction", "GET_GROUP_PROPERTIES")
            .build(),
            self.received_roles_response)

        # SYSTEM PROPERTIES: when we get a good update response, send a get request
        self.__prop_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "upd_sys_prop_1")
            .having("targetAction", "SET_PROPERTIES_BY_ID")
            .build(),
            self.get_system_properties_when_updated)

        # PROPERTIES: when we get a good update response, send a get request
        self.__prop_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "chg_prop")
            .having("responseCode", "OK")
            .having("targetAction", "SET_PROPERTIES_BY_ID")
            .build(),
            self.get_properties_when_updated)

        # PROPERTIES: when we get a good delete response, send a get request
        self.__prop_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "del_prop_1")
            .having("responseCode", "OK")
            .having("targetAction", "DELETE_NAMED_PROPERTIES")
            .build(),
            self.get_properties_when_updated)

        # PROPERTIES: when we get a good add response, send a get request
        self.__prop_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "add_prop")
            .having("responseCode", "OK")
            .having("targetAction", "CREATE_NAMED_PROPERTIES")
            .build(),
            self.get_properties_when_updated)

        # PLUG-INS: when we get a good update response, send a get request
        self.__prop_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "chg_plugin_1")
            .having("responseCode", "OK")
            .having("targetAction", "SET_PROPERTIES_BY_ID")
            .build(),
            self.get_plugins_when_updated)

        # PLUG-INS: when we get a good delete response, send a get request
        self.__prop_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "del_plugin_1")
            .having("responseCode", "OK")
            .having("targetAction", "DELETE_NAMED_PROPERTIES")
            .build(),
            self.get_plugins_when_updated)

        # PLUG-INS: when we get a good add response, send a get request
        self.__prop_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "add_plugin_1")
            .having("responseCode", "OK")
            .having("targetAction", "CREATE_NAMED_PROPERTIES")
            .build(),
            self.get_plugins_when_updated)

        # USERS: when we get a good update response, send a get request
        self.__prop_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "update_user_1")
            .having("responseCode", "OK")
            .having("targetAction", "SET_PROPERTIES_BY_ID")
            .build(),
            self.get_users_when_updated)

        # USERS: when we get a good delete response, send a get request
        self.__prop_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "del_user_1")
            .having("responseCode", "OK")
            .having("targetAction", "DELETE_PROPERTIES_BY_ID")
            .build(),
            self.get_users_when_updated)

        # USERS: when we get a good add response, send a get request
        self.__prop_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "add_user_1")
            .having("responseCode", "OK")
            .having("targetAction", "CREATE_NAMED_PROPERTIES")
            .build(),
            self.get_users_when_updated)

        # ROLES: when we get a good update response, send a get request
        self.__prop_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "update_role_1")
            .having("responseCode", "OK")
            .having("targetAction", "SET_PROPERTIES_BY_ID")
            .build(),
            self.get_roles_when_updated)

        # ROLES: when we get a good delete response, send a get request
        self.__prop_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "del_role_1")
            .having("responseCode", "OK")
            .having("targetAction", "DELETE_NAMED_PROPERTIES")
            .build(),
            self.get_roles_when_updated)

        # ROLES: when we get a good add response, send a get request
        self.__prop_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "add_role_1")
            .having("responseCode", "OK")
            .having("targetAction", "CREATE_NAMED_PROPERTIES")
            .build(),
            self.get_roles_when_updated)

    @staticmethod
    def find_value_in_properties(properties_list, property_name):
        for i in range(len(properties_list)):
            if properties_list[i]["name"] == property_name:
                return properties_list[i]["id"], properties_list[i]["value"]
        return None

    def request_role_field_mappings(self, request_id, action, mappings=None):
        try:
            self.__prop_service.send_role_field_mappings(request_id, action, mappings)
        except OSError as error:
            self.role_field_mappings_response.emit(request_id, action, False, str(error))

    def received_role_field_mappings_response(self, response):
        response = json.loads(response)
        request_id = response["requestId"]
        action = response["targetAction"]
        try:
            if response.get("responseCode") != "OK":
                self.role_field_mappings_response.emit(
                    request_id, action, False,
                    response.get("errorMessage") or decode(response.get("payload"))
                    or response.get("responseCode", "Request failed"))
                return
            if action == "DELETE_ROLE_FIELD_MAPPINGS":
                self.role_field_mappings_response.emit(request_id, action, True, None)
                return
            mappings = decode_and_parse(response["payload"])
            if not isinstance(mappings, list) or any(
                    not isinstance(mapping, dict)
                    or type(mapping.get("id")) is not int or mapping["id"] <= 0
                    or any(not isinstance(mapping.get(field), str)
                           for field in ("component", "action", "fieldName"))
                    for mapping in mappings):
                raise ValueError("Invalid role field mappings returned by the server")
        except (ValueError, TypeError, KeyError, UnicodeError) as error:
            self.role_field_mappings_response.emit(request_id, action, False, str(error))
            return
        self.role_field_mappings_response.emit(request_id, action, True, mappings)

    @staticmethod
    def extract_system_property_model(payload) -> SystemProperties:
        builder = SystemPropertiesBuilder()
        return builder \
            .with_system_name(*AdminController.find_value_in_properties(payload["properties"], "SystemName")) \
            .with_system_banner(*AdminController.find_value_in_properties(payload["properties"], "SystemBanner")) \
            .with_system_information(*AdminController.find_value_in_properties(payload["properties"], "SystemInfo")) \
            .with_description(*AdminController.find_value_in_properties(payload["properties"], "SystemDescription")) \
            .with_owner_name(*AdminController.find_value_in_properties(payload["properties"], "OwnerName")) \
            .with_owner_avatar(*AdminController.find_value_in_properties(payload["properties"], "OwnerAvatar")) \
            .with_subspace_version(*AdminController.find_value_in_properties(payload["properties"], "SubspaceVersion"))\
            .build()

    def get_system_properties_when_updated(self, resp):
        response = json.loads(resp)
        success = response.get("responseCode") == "OK"
        error = "" if success else (
            response.get("errorMessage") or decode(response.get("payload"))
            or response.get("responseCode", "Request failed"))
        self.system_properties_save_completed.emit(success, error)
        if success:
            self.get_system_properties()

    def get_system_properties(self):
        self.__prop_service.request_properties_by_group("system")

    def received_system_properties_response(self, resp):
        resp = json.loads(resp)
        payload = resp["payload"]
        payload = decode_and_parse(payload)
        self.__system_props_model.contents = AdminController.extract_system_property_model(payload)

    def update_system_properties(self, current_system_properties, new_system_properties) -> bool:
        return self.__prop_service.send_update_system_info(current_system_properties, new_system_properties)

    def get_properties_when_updated(self, resp):
        print("GET props WHEN UPDATED controller")
        self.get_properties()

    def get_properties(self):
        print("GET props controller")
        self.__prop_service.request_properties_by_group("properties")

    def received_properties_response(self, resp):
        resp = json.loads(resp)
        payload = resp["payload"]
        payload = decode_and_parse(payload)
        if payload is not None:
            self.__properties_model.contents = payload["properties"]
        else:
            self.__properties_model.contents = []

    def add_property(self, name, value):
        self.__prop_service.send_add_property(name, value)

    def update_property(self, id, name, value):
        self.__prop_service.send_update_property(id, name, value)

    def delete_property(self, name):
        self.__prop_service.send_delete_property(name)

    def get_plugins_when_updated(self, resp):
        print("GET plugins WHEN UPDATED controller")
        self.get_plugins()

    def get_plugins(self):
        self.__prop_service.request_properties_by_group("plugins")

    def received_plugins_response(self, resp):
        resp_json = json.loads(resp)
        payload = decode_and_parse(resp_json["payload"])

        plugins = {}
        print(payload)
        if payload["properties"] is not None:
            for i in range(len(payload["properties"])):
                decoded_value = base64.b64decode(payload["properties"][i]["value"])
                plugin_data = json.loads(decoded_value)

                plugin = PluginBuilder()\
                    .with_id(str(payload["properties"][i]["id"]))\
                    .with_name(payload["properties"][i]["name"])\
                    .with_version(plugin_data["version"])\
                    .with_key(plugin_data["key"])\
                    .with_description(plugin_data["description"])\
                    .build()

                plugins[plugin.id] = plugin
            self.__plugins_model.contents = plugins

    def add_plugin(self, name, version, key, description):
        self.__prop_service.send_add_plugin(name, version, key, description)

    def update_plugin(self, plugin_id, name, version, key, description):
        print("updating plugins controller")
        self.__prop_service.send_update_plugin(plugin_id, name, version, key, description)

    def delete_plugin(self, name):
        self.__prop_service.send_delete_plugin(name)

    def get_users_when_updated(self, resp):
        print("GET users WHEN UPDATED controller")
        self.get_users()

    def get_users(self):
        self.__prop_service.request_properties_by_group("users")

    def received_users_response(self, resp):
        resp = json.loads(resp)
        payload = decode_and_parse(resp["payload"])
        users = []
        print(payload)
        if payload["properties"] is not None:
            for i in range(len(payload["properties"])):
                decoded_value = base64.b64decode(payload["properties"][i]["value"])
                user_data = json.loads(decoded_value)

                user = UserBuilder() \
                    .with_id(str(payload["properties"][i]["id"])) \
                    .with_first_name(user_data.get("firstName")) \
                    .with_last_name(user_data.get("lastName")) \
                    .with_ip_address(user_data.get("ipAddress")) \
                    .with_first_log_in(user_data.get("firstLogIn")) \
                    .with_last_log_in(user_data.get("lastLogIn")) \
                    .exclude_from_lookup(user_data.get("excludeFromLookup")) \
                    .banned(user_data.get("banned")) \
                    .black_listed(user_data.get("blackListed")) \
                    .with_role_ids(user_data.get("assignedRoleIds")) \
                    .with_password(user_data.get("passwordHash")) \
                    .build()

                users.append(user)
            self.__users_model.contents = users

    def add_user(self, new_user):
        self.__prop_service.send_add_user(new_user)

    def update_user(self, updated_user):
        self.__prop_service.send_update_user(updated_user)

    def delete_user(self, id):
        self.__prop_service.send_delete_user(id)

    def get_roles_when_updated(self, resp):
        print("GET roles WHEN UPDATED controller")
        self.get_roles()

    def get_roles(self):
        self.__prop_service.request_properties_by_group("roles")

    def received_roles_response(self, resp):
        resp_json = json.loads(resp)
        payload = decode_and_parse(resp_json["payload"])
        roles = {}
        print(payload)
        if payload["properties"] is not None:
            for i in range(len(payload["properties"])):
                decoded_value = base64.b64decode(payload["properties"][i]["value"])
                role_data = json.loads(decoded_value)

                role = RoleBuilder() \
                    .with_id(str(payload["properties"][i]["id"])) \
                    .with_name(payload["properties"][i]["name"]) \
                    .enabled(role_data.get("enabled")) \
                    .with_date_created(role_data.get("dateCreated")) \
                    .super_admin(role_data.get("superAdmin")) \
                    .view_props(role_data.get("viewProps")) \
                    .edit_props(role_data.get("editProps")) \
                    .view_feeds(role_data.get("viewFeeds")) \
                    .subscribe_feeds(role_data.get("subscribeFeeds")) \
                    .view_messages(role_data.get("viewMessages")) \
                    .post_messages(role_data.get("postMessages")) \
                    .user_lookup(role_data.get("userLookup")) \
                    .all_plugins(role_data.get("allPlugins")) \
                    .connect_remotely(role_data.get("connectRemotely")) \
                    .limit_conn_time(role_data.get("limitConnTime")) \
                    .minutes_limit(role_data.get("minutesLimit")) \
                    .limit_daily_conns(role_data.get("limitDailyConns")) \
                    .max_daily_conns(role_data.get("maxDailyConns")) \
                    .accessible_plugins(role_data.get("accessiblePlugins")) \
                    .build()

                roles[role.id] = role
            self.__roles_model.contents = roles

    def add_role(self, new_role):
        self.__prop_service.send_add_role(new_role)

    def update_role(self, updated_role):
        self.__prop_service.send_update_role(updated_role)

    def delete_role(self, name):
        self.__prop_service.send_delete_role(name)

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
