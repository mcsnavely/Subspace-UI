import base64
import json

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
from utils.utilities import decode_and_parse


class AdminController:
    def __init__(self, prop_service: PropertiesService):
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
            .having("responseCode", "OK")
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

    def get_system_properties_when_updated(self, resp):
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
            self.__properties_model.contents = payload["Properties"]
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
        if payload["Properties"] is not None:
            for i in range(len(payload["Properties"])):
                decoded_value = base64.b64decode(payload["Properties"][i]["Value"])
                plugin_data = json.loads(decoded_value)

                plugin = PluginBuilder()\
                    .with_id(str(payload["Properties"][i]["Id"]))\
                    .with_name(payload["Properties"][i]["Name"])\
                    .with_version(plugin_data["Version"])\
                    .with_key(plugin_data["Key"])\
                    .with_description(plugin_data["Description"])\
                    .build()

                plugins[plugin.Id] = plugin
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
        if payload["Properties"] is not None:
            for i in range(len(payload["Properties"])):
                decoded_value = base64.b64decode(payload["Properties"][i]["Value"])
                user_data = json.loads(decoded_value)

                user = UserBuilder() \
                    .with_id(str(payload["Properties"][i]["Id"])) \
                    .with_first_name(user_data.get("FirstName")) \
                    .with_last_name(user_data.get("LastName")) \
                    .with_ip_address(user_data.get("IpAddress")) \
                    .with_first_log_in(user_data.get("FirstLogIn")) \
                    .with_last_log_in(user_data.get("LastLogIn")) \
                    .exclude_from_lookup(user_data.get("ExcludeFromLookup")) \
                    .banned(user_data.get("Banned")) \
                    .black_listed(user_data.get("BlackListed")) \
                    .with_role_ids(user_data.get("AssignedRoleIds")) \
                    .with_password(user_data.get("PasswordHash")) \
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
        if payload["Properties"] is not None:
            for i in range(len(payload["Properties"])):
                decoded_value = base64.b64decode(payload["Properties"][i]["Value"])
                role_data = json.loads(decoded_value)

                role = RoleBuilder() \
                    .with_id(str(payload["Properties"][i]["Id"])) \
                    .with_name(payload["Properties"][i]["Name"]) \
                    .enabled(role_data.get("Enabled")) \
                    .with_date_created(role_data.get("DateCreated")) \
                    .super_admin(role_data.get("SuperAdmin")) \
                    .view_props(role_data.get("ViewProps")) \
                    .edit_props(role_data.get("EditProps")) \
                    .view_feeds(role_data.get("ViewFeeds")) \
                    .subscribe_feeds(role_data.get("SubscribeFeeds")) \
                    .view_messages(role_data.get("ViewMessages")) \
                    .post_messages(role_data.get("PostMessages")) \
                    .user_lookup(role_data.get("UserLookup")) \
                    .all_plugins(role_data.get("AllPlugins")) \
                    .connect_remotely(role_data.get("ConnectRemotely")) \
                    .limit_conn_time(role_data.get("LimitConnTime")) \
                    .minutes_limit(role_data.get("MinutesLimit")) \
                    .limit_daily_conns(role_data.get("LimitDailyConns")) \
                    .max_daily_conns(role_data.get("MaxDailyConns")) \
                    .accessible_plugins(role_data.get("AccessiblePlugins")) \
                    .build()

                roles[role.Id] = role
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
