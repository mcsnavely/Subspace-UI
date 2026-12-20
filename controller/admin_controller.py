import base64
import json
import logging
import re
from uuid import uuid4

from PyQt5.QtCore import QObject, pyqtSignal

from controller.data_transfer_objects.plugin_model import PluginBuilder
from controller.data_transfer_objects.system_properties import SystemPropertiesBuilder, SystemProperties
from controller.data_transfer_objects.user_model import UserBuilder
from controller.data_transfer_objects.user_role_model import RoleBuilder
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.services.properties_service import PropertiesService
from controller.services.files_service import FilesService
from model.plugins_model import PluginsModel
from model.properties_model import PropertiesModel
from model.roles_model import RolesModel
from model.system_properties_model import SystemPropertiesModel
from model.users_model import UsersModel
from utils.utilities import decode, decode_and_parse
from utils.file_catalog import validate_file_configuration


class AdminController(QObject):
    accepted_user_role_save_completed = pyqtSignal(bool, str)
    role_field_mappings_response = pyqtSignal(str, str, bool, object)
    system_properties_save_completed = pyqtSignal(bool, str)
    file_configuration_received = pyqtSignal(bool, str, object)
    file_configuration_save_completed = pyqtSignal(bool, str)
    file_directory_scan_completed = pyqtSignal(bool, str, object)
    file_compaction_completed = pyqtSignal(bool, str, int)
    user_save_completed = pyqtSignal(bool, str)

    def __init__(self, prop_service: PropertiesService, files_service=None, plugin_runtime=None):
        super().__init__()
        self.plugin_runtime = plugin_runtime
        self.__prop_service = prop_service
        self.__files_service = files_service or FilesService(prop_service.network)
        self.plugin_network = prop_service.network
        self.__system_props_model = SystemPropertiesModel()
        self.__properties_model = PropertiesModel()
        self.__plugins_model = PluginsModel()
        self.__users_model = UsersModel()
        self.__group_ids = {}
        self.__roles_model = RolesModel()
        self.__file_configuration_id = None
        self.__pending_file_request = None
        for action in FilesService.ACTIONS:
            self.__files_service.add_message_listener(
                MessageMatcherBuilder(False).having("targetAction", action).build(),
                self.received_file_response)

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

        for action in ("CREATE_NAMED_PROPERTIES", "SET_PROPERTIES_BY_ID"):
            self.__prop_service.add_message_listener(
                MessageMatcherBuilder(False).having("requestId", "accepted_user_role")
                .having("targetAction", action).build(), self.received_accepted_user_role_response)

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

    def get_file_configuration(self):
        self.send_file_request("GET_FILE_CONFIGURATION")

    def scan_file_directory(self, root, exclude_regex):
        logging.getLogger(__name__).debug("Requesting server file directory scan")
        self.send_file_request("SCAN_FILE_DIRECTORY", {"root": root, "excludeRegex": exclude_regex})

    @property
    def has_file_configuration(self):
        return self.__file_configuration_id is not None

    @property
    def files_network(self):
        return self.__files_service.network

    def cancel_file_request(self):
        self.__pending_file_request = None

    def send_file_request(self, action, payload=None):
        request_id = str(uuid4())
        self.__pending_file_request = (request_id, action)
        try:
            self.__files_service.send_action(request_id, action, payload)
        except OSError as error:
            self.__pending_file_request = None
            if action == "GET_FILE_CONFIGURATION":
                self.file_configuration_received.emit(False, str(error), None)
            elif action == "SCAN_FILE_DIRECTORY":
                self.file_directory_scan_completed.emit(False, str(error), None)
            elif action == "COMPACT_FILE_ENTRIES":
                self.file_compaction_completed.emit(False, str(error), 0)
            else:
                self.file_configuration_save_completed.emit(False, str(error))

    def received_file_response(self, response):
        response = json.loads(response)
        if self.__pending_file_request != (response.get("requestId"), response.get("targetAction")):
            return
        self.__pending_file_request = None
        if response["targetAction"] == "GET_FILE_CONFIGURATION":
            self.received_file_configuration(response)
        elif response["targetAction"] == "SCAN_FILE_DIRECTORY":
            self.received_file_directory_scan(response)
        elif response["targetAction"] == "COMPACT_FILE_ENTRIES":
            self.received_file_compaction(response)
        else:
            self.received_file_configuration_save(response)

    def received_file_directory_scan(self, response):
        try:
            if response.get("responseCode") != "OK":
                raise ValueError(response.get("errorMessage") or decode(response.get("payload"))
                                 or response.get("responseCode", "Scan failed"))
            configuration = validate_file_configuration(decode_and_parse(response["payload"]))
            if not configuration["entries"]:
                raise ValueError("The server returned no scan entries, not even the root directory.")
            if configuration.get("id") != 0 or any(
                    type(entry.get("id")) is not int or entry["id"] != 0
                    for entry in configuration["entries"]):
                raise ValueError("Invalid scanned file metadata ids.")
        except (ValueError, TypeError, KeyError, UnicodeError) as error:
            logging.getLogger(__name__).warning(
                "Server file directory scan failed (response code: %s)", response.get("responseCode"))
            self.file_directory_scan_completed.emit(False, str(error), None)
            return
        logging.getLogger(__name__).debug("Server file directory scan returned %s entries", len(configuration["entries"]))
        self.file_directory_scan_completed.emit(True, "", configuration)

    def received_file_configuration(self, response):
        try:
            if response.get("responseCode") == "NOT_FOUND":
                self.__file_configuration_id = None
                self.file_configuration_received.emit(
                    True, "", {"id": 0, "root": "", "excludeRegex": "", "entries": []})
                return
            if response.get("responseCode") != "OK":
                raise ValueError(response.get("errorMessage") or decode(response.get("payload"))
                                 or response.get("responseCode", "Request failed"))
            configuration = validate_file_configuration(decode_and_parse(response["payload"]))
            if type(configuration.get("id")) is not int or configuration["id"] != 1:
                raise ValueError("Invalid file configuration id.")
            if any(type(entry.get("id")) is not int or entry["id"] <= 0
                   for entry in configuration["entries"]):
                raise ValueError("Invalid file entry id.")
            for entry in configuration["entries"]:
                entry.setdefault("exists", True)
                if type(entry["exists"]) is not bool:
                    raise ValueError("Invalid file entry existence status.")
        except (ValueError, TypeError, KeyError, UnicodeError, re.error) as error:
            self.file_configuration_received.emit(False, str(error), None)
            return
        self.__file_configuration_id = configuration["id"]
        self.file_configuration_received.emit(True, "", configuration)

    def save_file_configuration(self, configuration):
        try:
            validate_file_configuration(configuration)
        except (ValueError, re.error) as error:
            self.file_configuration_save_completed.emit(False, str(error))
            return
        action = "UPDATE_FILE_CONFIGURATION" if self.has_file_configuration else "CREATE_FILE_CONFIGURATION"
        self.send_file_request(action, {"configuration": configuration})

    def delete_file_configuration(self):
        self.send_file_request("DELETE_FILE_CONFIGURATION")

    def compact_file_entries(self):
        self.send_file_request("COMPACT_FILE_ENTRIES")

    def create_file_entry(self, entry):
        self.send_file_request("CREATE_FILE_ENTRY", {"entry": entry})

    def update_file_entry(self, entry):
        self.send_file_request("UPDATE_FILE_ENTRY", {"entry": entry})

    def delete_file_entry(self, entry_id):
        self.send_file_request("DELETE_FILE_ENTRY", {"id": entry_id})

    def received_file_compaction(self, response):
        try:
            if response.get("responseCode") != "OK":
                raise ValueError(response.get("errorMessage") or decode(response.get("payload"))
                                 or response.get("responseCode", "Compaction failed"))
            removed_count = decode_and_parse(response["payload"])
            if type(removed_count) is not int or removed_count < 0:
                raise ValueError("Invalid file compaction result.")
        except (ValueError, TypeError, KeyError, UnicodeError) as error:
            self.file_compaction_completed.emit(False, str(error), 0)
            return
        self.file_compaction_completed.emit(True, "", removed_count)

    def received_file_configuration_save(self, response):
        success = response.get("responseCode") == "OK"
        error = "" if success else (response.get("errorMessage") or decode(response.get("payload"))
                                    or response.get("responseCode", "Request failed"))
        self.file_configuration_save_completed.emit(success, error)
        if success:
            self.get_file_configuration()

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
        group_ids = {prop["groupId"] for prop in payload["properties"]}
        if len(group_ids) == 1:
            builder.with_group_id(group_ids.pop())
        return builder \
            .with_system_name(*AdminController.find_value_in_properties(payload["properties"], "SystemName")) \
            .with_system_banner(*AdminController.find_value_in_properties(payload["properties"], "SystemBanner")) \
            .with_system_information(*AdminController.find_value_in_properties(payload["properties"], "SystemInfo")) \
            .with_description(*AdminController.find_value_in_properties(payload["properties"], "SystemDescription")) \
            .with_owner_name(*AdminController.find_value_in_properties(payload["properties"], "OwnerName")) \
            .with_owner_avatar(*AdminController.find_value_in_properties(payload["properties"], "OwnerAvatar")) \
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
        self._remember_group_id("properties", payload)
        if payload is not None:
            self.__properties_model.contents = payload["properties"]
        else:
            self.__properties_model.contents = []

    def add_property(self, name, value):
        self.__prop_service.send_add_property(name, value, self.__group_ids.get("properties"))

    def save_accepted_user_role(self, property_id, role_id):
        self.__prop_service.send_accepted_user_role(property_id, role_id, self.__group_ids.get("properties"))

    def received_accepted_user_role_response(self, resp):
        response = json.loads(resp)
        success = response.get("responseCode") == "OK"
        error = "" if success else (response.get("errorMessage") or decode(response.get("payload"))
                                     or response.get("responseCode", "Request failed"))
        self.accepted_user_role_save_completed.emit(success, error)
        if success:
            self.get_properties()

    def update_property(self, id, name, value):
        self.__prop_service.send_update_property(id, name, value, self.__group_ids.get("properties"))

    def delete_property(self, name):
        self._delete_named("properties", name, self.__prop_service.send_delete_property)

    def get_plugins_when_updated(self, resp):
        print("GET plugins WHEN UPDATED controller")
        self.get_plugins()

    def get_plugins(self):
        self.__prop_service.request_properties_by_group("plugins")

    def received_plugins_response(self, resp):
        resp_json = json.loads(resp)
        payload = decode_and_parse(resp_json["payload"])

        plugins = {}
        self._remember_group_id("plugins", payload)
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
        self.__prop_service.send_add_plugin(name, version, key, description, self.__group_ids.get("plugins"))

    def update_plugin(self, plugin_id, name, version, key, description):
        self.__prop_service.send_update_plugin(plugin_id, name, version, key, description,
                                               self.__group_ids.get("plugins"))

    def delete_plugin(self, name):
        self._delete_named("plugins", name, self.__prop_service.send_delete_plugin)

    def get_users_when_updated(self, resp):
        response = json.loads(resp)
        success = response.get("responseCode") == "OK"
        error = "" if success else (
            response.get("errorMessage") or decode(response.get("payload")) or "Unable to save user.")
        if success:
            logging.getLogger(__name__).info("Server confirmed user save")
        else:
            logging.getLogger(__name__).warning("User save failed: %s", error)
        self.user_save_completed.emit(success, error)
        if success:
            self.get_users()

    def get_users(self):
        self.__prop_service.request_properties_by_group("users")

    def received_users_response(self, resp):
        resp = json.loads(resp)
        payload = decode_and_parse(resp["payload"])
        users = []
        self._remember_group_id("users", payload)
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
        logging.getLogger(__name__).debug("Loaded %s users in property group %s",
                                         len(users), self.__group_ids.get("users"))
        self.__users_model.contents = users

    def add_user(self, new_user):
        self._save_user(new_user, create=True)

    def update_user(self, updated_user):
        self._save_user(updated_user, create=False)

    def _save_user(self, user, *, create):
        group_id = self.__group_ids.get("users")
        if group_id is None:
            error = "Users have not loaded a valid property group. Reconnect to the server and retry."
            logging.getLogger(__name__).warning("User save blocked: %s", error)
            self.user_save_completed.emit(False, error)
            return
        if create:
            self.__prop_service.send_add_user(user, group_id)
        else:
            self.__prop_service.send_update_user(user, group_id)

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
        self._remember_group_id("roles", payload)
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
                    .view_users(role_data.get("viewUsers")) \
                    .chat_rooms(role_data.get("chatRooms")) \
                    .six_degrees(role_data.get("sixDegrees")) \
                    .user_lookup(role_data.get("userLookup")) \
                    .all_plugins(role_data.get("allPlugins")) \
                    .connect_remotely(role_data.get("connectRemotely")) \
                    .upload_files(role_data.get("uploadFiles")) \
                    .download_files(role_data.get("downloadFiles")) \
                    .view_files(role_data.get("viewFiles")) \
                    .limit_conn_time(role_data.get("limitConnTime")) \
                    .minutes_limit(role_data.get("minutesLimit")) \
                    .limit_daily_conns(role_data.get("limitDailyConns")) \
                    .max_daily_conns(role_data.get("maxDailyConns")) \
                    .accessible_plugins(role_data.get("accessiblePlugins")) \
                    .build()

                roles[role.id] = role
        self.__roles_model.contents = roles

    def add_role(self, new_role):
        self.__prop_service.send_add_role(new_role, self.__group_ids.get("roles"))

    def update_role(self, updated_role):
        self.__prop_service.send_update_role(updated_role, self.__group_ids.get("roles"))

    def delete_role(self, name):
        self._delete_named("roles", name, self.__prop_service.send_delete_role)

    def _remember_group_id(self, group_name, payload):
        properties = (payload or {}).get("properties") or []
        group_ids = {prop.get("groupId") for prop in properties}
        group_id = group_ids.pop() if len(group_ids) == 1 else None
        if type(group_id) is int and group_id > 0:
            self.__group_ids[group_name] = group_id
        else:
            self.__group_ids.pop(group_name, None)
            if properties:
                logging.getLogger(__name__).warning("Loaded %s without a single valid property-group ID", group_name)

    def _delete_named(self, group_name, name, send_delete):
        group_id = self.__group_ids.get(group_name)
        if group_id is None:
            logging.getLogger(__name__).warning(
                "Delete from %s blocked: no loaded property-group ID. Reload and retry.", group_name)
            return
        send_delete(name, group_id)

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
