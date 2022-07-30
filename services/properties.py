import base64
import json

from PyQt5.QtCore import QObject, pyqtSignal

from data_transfer_objects.plugin_model import PluginBuilder
from data_transfer_objects.user_role_model import RoleBuilder


class PropertiesService(QObject):

    roles_changed = pyqtSignal(dict)
    plugins_changed = pyqtSignal(dict)

    def __init__(self, socket, protocol):
        super().__init__()
        self.__socket = socket
        self.__protocol = protocol
        self.__roles = None
        self.__retrieve_roles()
        self.__plugins = None
        self.__retrieve_plugins()

    @staticmethod
    def create_socket_message(request_id, target_key, target_action, payload):
        payload_bytes = payload.encode("utf-8")
        base64_bytes = base64.b64encode(payload_bytes)
        return b'{"requestId":"' + request_id.encode("utf-8") + b'","originator":"",' \
                                                                b'"originatorType":1,"targetType":0,"targetKey":"' + \
               target_key.encode("utf-8") + \
               b'","targetAction":"' + target_action.encode("utf-8") + \
               b'","payLoadType":0,"payload":"' + base64_bytes + b'"}'

    def __retrieve_plugins(self):
        payload = self.read_properties_by_group("plugins")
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

            if self.__plugins != plugins:
                self.__plugins = plugins
                self.plugins_changed.emit(self.__plugins)

    def __retrieve_roles(self):
        payload = self.read_properties_by_group("roles")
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

        if self.__roles != roles:
            self.__roles = roles
            self.roles_changed.emit(self.__roles)

    def get_roles(self):
        return self.__roles

    def send_add_role(self, new_role):
        payload = '{"PropertyName":"","GroupId":0,"GroupName":"Testing","Properties":[{' \
                  '"Id":0,"Name":"' + new_role.Name + '","GroupId":5,"GroupName":"","Value":"' + \
                  base64.b64encode(json.dumps(new_role, default=lambda obj: obj.__dict__).encode("utf-8")) \
                      .decode("utf-8") + '"}]}'

        add_role_message = \
            self.create_socket_message("add_role_1", "AdminComponent", "CREATE_NAMED_PROPERTIES", payload)
        self.__protocol.send_all(self.__socket, add_role_message)
        self.__retrieve_roles()

    def send_update_role(self, updated_role):
        payload = '{"PropertyName":"","GroupId":0,"GroupName":"Testing","Properties":[{' \
                  '"Id":' + updated_role.Id + ',"Name":"' + updated_role.Name + \
                  '","GroupId":5,"GroupName":"","Value":"' + \
                  base64.b64encode(json.dumps(updated_role, default=lambda obj: obj.__dict__).encode("utf-8")) \
                      .decode("utf-8") + '"}]}'

        update_role_message = self.create_socket_message("update_role_1", "AdminComponent", "SET_PROPERTIES_BY_ID", payload)
        self.__protocol.send_all(self.__socket, update_role_message)
        self.__retrieve_roles()

    def send_delete_role(self, name):
        payload = '{"PropertyName":"","GroupId":5,"GroupName":"","Properties":[{' \
                  '"Id":0,"Name":"' + name + '","GroupId":0,"GroupName":"","Value":""}]}'
        del_role_message = self.create_socket_message("del_role_1", "AdminComponent", "DELETE_NAMED_PROPERTIES", payload)
        self.__protocol.send_all(self.__socket, del_role_message)
        self.__retrieve_roles()

    def send_add_property(self, name, value):
        payload = '{"PropertyName":"","GroupId":0,"GroupName":"Testing","Properties":[{' \
                  '"Id":0,"Name":"' + name + '","GroupId":1,"GroupName":"","Value":"' + value + '"}]}'
        add_property_message = self.create_socket_message("add_prop_1", "AdminComponent", "CREATE_NAMED_PROPERTIES", payload)
        self.__protocol.send_all(self.__socket, add_property_message)

    def send_delete_property(self, name):
        payload = '{"PropertyName":"","GroupId":1,"GroupName":"Testing","Properties":[{' \
                  '"Id":0,"Name":"' + name + '","GroupId":0,"GroupName":"","Value":""}]}'
        del_property_message = self.create_socket_message("del_prop_1", "AdminComponent", "DELETE_NAMED_PROPERTIES", payload)
        self.__protocol.send_all(self.__socket, del_property_message)

    def send_update_property(self, prop_id, name, value):
        payload = '{"PropertyName":"","GroupId":0,"GroupName":"Properties","Properties":[{' \
                  '"Id":' + prop_id + ',"Name":"' + name + '","GroupId":1,"GroupName":"","Value":"' + value + '"}]}'
        chg_property_message = self.create_socket_message("chg_prop_1", "AdminComponent", "SET_PROPERTIES_BY_ID", payload)
        self.__protocol.send_all(self.__socket, chg_property_message)

    def get_plugins(self):
        return self.__plugins

    def send_add_plugin(self, name, version, key, description):
        plugin_data = {"Version": version, "Key": key, "Description": description}
        payload = '{"PropertyName":"","GroupId":0,"GroupName":"Testing","Properties":[{' \
                  '"Id":0,"Name":"' + name + '","GroupId":3,"GroupName":"","Value":"' + \
                  base64.b64encode(json.dumps(plugin_data).encode("utf-8")).decode("utf-8") + '"}]}'
        add_property_message = \
            self.create_socket_message("add_plugin_1", "AdminComponent", "CREATE_NAMED_PROPERTIES", payload)
        self.__protocol.send_all(self.__socket, add_property_message)
        self.__retrieve_plugins()

    def send_delete_plugin(self, name):
        payload = '{"PropertyName":"","GroupId":3,"GroupName":"","Properties":[{' \
                  '"Id":0,"Name":"' + name + '","GroupId":0,"GroupName":"","Value":""}]}'
        del_property_message = self.create_socket_message("del_prop_1", "AdminComponent", "DELETE_NAMED_PROPERTIES", payload)
        self.__protocol.send_all(self.__socket, del_property_message)
        self.__retrieve_plugins()

    def send_update_plugin(self, plugin_id, name, version, key, description):
        plugin_data = {"Version": version, "Key": key, "Description": description}
        payload = '{"PropertyName":"","GroupId":0,"GroupName":"Properties","Properties":[{' \
                  '"Id":' + plugin_id + ',"Name":"' + name + '","GroupId":3,"GroupName":"","Value":"' + \
                  base64.b64encode(json.dumps(plugin_data).encode("utf-8")).decode("utf-8") + '"}]}'

        chg_property_message = self.create_socket_message("chg_prop_1", "AdminComponent", "SET_PROPERTIES_BY_ID", payload)
        self.__protocol.send_all(self.__socket, chg_property_message)
        self.__retrieve_plugins()

    def send_add_user(self, new_user):
        payload = '{"PropertyName":"","GroupId":0,"GroupName":"Testing","Properties":[{' \
                  '"Id":0,"Name":"' + new_user.FirstName + "." + new_user.LastName + '","GroupId":4,"GroupName":"","Value":"' + \
                  base64.b64encode(json.dumps(new_user, default=lambda obj: obj.__dict__).encode("utf-8")) \
                      .decode("utf-8") + '"}]}'

        add_user_message = \
            self.create_socket_message("add_user_1", "AdminComponent", "CREATE_NAMED_PROPERTIES", payload)
        self.__protocol.send_all(self.__socket, add_user_message)

    def send_update_user(self, updated_user):
        payload = '{"PropertyName":"","GroupId":0,"GroupName":"Testing","Properties":[{' \
                  '"Id":' + updated_user.Id + ',"Name":"' + updated_user.FirstName + "." + updated_user.LastName + \
                  '","GroupId":4,"GroupName":"","Value":"' + \
                  base64.b64encode(json.dumps(updated_user, default=lambda obj: obj.__dict__).encode("utf-8")) \
                      .decode("utf-8") + '"}]}'

        update_user_message = self.create_socket_message("update_user_1", "AdminComponent", "SET_PROPERTIES_BY_ID", payload)
        self.__protocol.send_all(self.__socket, update_user_message)

    def send_delete_user(self, name):
        payload = '{"PropertyName":"","GroupId":4,"GroupName":"","Properties":[{' \
                  '"Id":0,"Name":"' + name + '","GroupId":0,"GroupName":"","Value":""}]}'
        del_user_message = self.create_socket_message("del_user_1", "AdminComponent", "DELETE_NAMED_PROPERTIES", payload)
        self.__protocol.send_all(self.__socket, del_user_message)

    def send_update_system_info(self, old_system_properties, new_system_properties):
        payload_template = '{{"PropertyName":"","GroupId":0,"GroupName":"Properties","Properties":[{properties}]}}'
        property_template = '{{"Id":{item_id},"Name":"{name}","GroupId":2,"GroupName":"","Value":"{value}"}},'
        properties = ""

        if old_system_properties.get_system_name()[1].strip() != new_system_properties.get_system_name()[1].strip():
            properties += property_template.format(
                item_id=new_system_properties.get_system_name()[0],
                name="SystemName",
                value=new_system_properties.get_system_name()[1])

        if old_system_properties.get_description()[1].strip() != new_system_properties.get_description()[1].strip():
            properties += property_template.format(
                item_id=new_system_properties.get_description()[0],
                name="SystemDescription",
                value=new_system_properties.get_description()[1])

        if old_system_properties.get_system_information()[1].strip() != new_system_properties.get_system_information()[1].strip():
            properties += property_template.format(
                item_id=new_system_properties.get_system_information()[0],
                name="SystemInfo",
                value=new_system_properties.get_system_information()[1])

        if old_system_properties.get_owner_name()[1].strip() != new_system_properties.get_owner_name()[1].strip():
            properties += property_template.format(
                item_id=new_system_properties.get_owner_name()[0],
                name="OwnerName",
                value=new_system_properties.get_owner_name()[1])

        if old_system_properties.get_system_banner()[1].strip() != new_system_properties.get_system_banner()[1].strip():
            properties += property_template.format(
                item_id=new_system_properties.get_system_banner()[0],
                name="SystemBanner",
                value=new_system_properties.get_system_banner()[1])

        if old_system_properties.get_owner_avatar()[1].strip() != new_system_properties.get_owner_avatar()[1].strip():
            properties += property_template.format(
                item_id=new_system_properties.get_owner_avatar()[0],
                name="OwnerAvatar",
                value=new_system_properties.get_owner_avatar()[1])

        properties = properties.rstrip(",")
        if len(properties) > 0:
            payload = payload_template.format(properties=properties)
            message = self.create_socket_message("upd_sys_prop_1", "AdminComponent", "SET_PROPERTIES_BY_ID", payload)
            self.__protocol.send_all(self.__socket, message)
            return True
        return False

    def read_properties_by_group(self, group_name):
        payload = '{"PropertyName":"","GroupId":0,"GroupName":"' + group_name + '","Properties":null}'
        get_property_message = \
            self.create_socket_message("get_props_1", "AdminComponent", "GET_GROUP_PROPERTIES", payload)
        resp = self.__protocol.send_all(self.__socket, get_property_message)

        resp_json = json.loads(resp)
        resp_json["payload"] = base64.b64decode(resp_json["payload"]).decode('utf-8')
        payload = json.loads(resp_json["payload"])
        print(resp_json["payload"])
        return payload
