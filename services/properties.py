import base64
import json

from data_transfer_objects.system_properties import SystemPropertiesBuilder
from messaging.messages import create_socket_message, send_all


def find_value_in_properties(properties_list, property_name):
    for i in range(len(properties_list)):
        if properties_list[i]["Name"] == property_name:
            return properties_list[i]["Id"], properties_list[i]["Value"]
    return None


def extract_system_property_model(payload):
    builder = SystemPropertiesBuilder()
    return builder.with_system_name(*find_value_in_properties(payload["Properties"], "SystemName")) \
        .with_system_banner(*find_value_in_properties(payload["Properties"], "SystemBanner")) \
        .with_system_information(*find_value_in_properties(payload["Properties"], "SystemInfo")) \
        .with_description(*find_value_in_properties(payload["Properties"], "SystemDescription")) \
        .with_owner_name(*find_value_in_properties(payload["Properties"], "OwnerName")) \
        .with_owner_avatar(*find_value_in_properties(payload["Properties"], "OwnerAvatar")) \
        .with_subspace_version(*find_value_in_properties(payload["Properties"], "SubspaceVersion")) \
        .build()


class PropertiesService:

    def __init__(self, socket):
        self.socket = socket

    def send_add_property(self, name, value):
        payload = '{"PropertyName":"","GroupId":0,"GroupName":"Testing","Properties":[{' \
                  '"Id":0,"Name":"' + name + '","GroupId":1,"GroupName":"","Value":"' + value + '"}]}'
        add_property_message = create_socket_message("add_prop_1", "AdminComponent", "CREATE_NAMED_PROPERTIES", payload)
        send_all(self.socket, add_property_message)

    def send_delete_property(self, name):
        payload = '{"PropertyName":"","GroupId":1,"GroupName":"Testing","Properties":[{' \
                  '"Id":0,"Name":"' + name + '","GroupId":0,"GroupName":"","Value":""}]}'
        del_property_message = create_socket_message("del_prop_1", "AdminComponent", "DELETE_NAMED_PROPERTIES", payload)
        send_all(self.socket, del_property_message)

    def send_update_property(self, prop_id, name, value):
        payload = '{"PropertyName":"","GroupId":0,"GroupName":"Properties","Properties":[{' \
                  '"Id":' + prop_id + ',"Name":"' + name + '","GroupId":1,"GroupName":"","Value":"' + value + '"}]}'
        chg_property_message = create_socket_message("chg_prop_1", "AdminComponent", "SET_PROPERTIES_BY_ID", payload)
        send_all(self.socket, chg_property_message)

    def send_add_plugin(self, name, version, key, description):
        plugin_data = {"Version": version, "Key": key, "Description": description}
        payload = '{"PropertyName":"","GroupId":0,"GroupName":"Testing","Properties":[{' \
                  '"Id":0,"Name":"' + name + '","GroupId":3,"GroupName":"","Value":"' + \
                  base64.b64encode(json.dumps(plugin_data).encode("utf-8")).decode("utf-8") + '"}]}'
        add_property_message = \
            create_socket_message("add_plugin_1", "AdminComponent", "CREATE_NAMED_PROPERTIES", payload)
        send_all(self.socket, add_property_message)

    def send_delete_plugin(self, name):
        payload = '{"PropertyName":"","GroupId":3,"GroupName":"","Properties":[{' \
                  '"Id":0,"Name":"' + name + '","GroupId":0,"GroupName":"","Value":""}]}'
        del_property_message = create_socket_message("del_prop_1", "AdminComponent", "DELETE_NAMED_PROPERTIES", payload)
        send_all(self.socket, del_property_message)

    def send_update_plugin(self, plugin_id, name, version, key, description):
        plugin_data = {"Version": version, "Key": key, "Description": description}
        payload = '{"PropertyName":"","GroupId":0,"GroupName":"Properties","Properties":[{' \
                  '"Id":' + plugin_id + ',"Name":"' + name + '","GroupId":3,"GroupName":"","Value":"' + \
                  base64.b64encode(json.dumps(plugin_data).encode("utf-8")).decode("utf-8") + '"}]}'

        chg_property_message = create_socket_message("chg_prop_1", "AdminComponent", "SET_PROPERTIES_BY_ID", payload)
        send_all(self.socket, chg_property_message)

    def send_update_system_info(self, old_system_properties, new_system_properties):
        payload_template = '{{"PropertyName":"","GroupId":0,"GroupName":"Properties","Properties":[{properties}]}}'
        property_template = '{{"Id":{item_id},"Name":"{name}","GroupId":2,"GroupName":"","Value":"{value}"}},'
        properties = ""

        if old_system_properties.get_system_name()[1] != new_system_properties.get_system_name()[1]:
            properties += property_template.format(
                item_id=new_system_properties.get_system_name()[0],
                name="SystemName",
                value=new_system_properties.get_system_name()[1])

        if old_system_properties.get_description()[1] != new_system_properties.get_description()[1]:
            properties += property_template.format(
                item_id=new_system_properties.get_description()[0],
                name="SystemDescription",
                value=new_system_properties.get_description()[1])

        if old_system_properties.get_system_information()[1] != new_system_properties.get_system_information()[1]:
            properties += property_template.format(
                item_id=new_system_properties.get_system_information()[0],
                name="SystemInfo",
                value=new_system_properties.get_system_information()[1])

        if old_system_properties.get_owner_name()[1] != new_system_properties.get_owner_name()[1]:
            properties += property_template.format(
                item_id=new_system_properties.get_owner_name()[0],
                name="OwnerName",
                value=new_system_properties.get_owner_name()[1])

        if old_system_properties.get_system_banner()[1] != new_system_properties.get_system_banner()[1]:
            properties += property_template.format(
                item_id=new_system_properties.get_system_banner()[0],
                name="SystemBanner",
                value=new_system_properties.get_system_banner()[1])

        if old_system_properties.get_owner_avatar()[1] != new_system_properties.get_owner_avatar()[1]:
            properties += property_template.format(
                item_id=new_system_properties.get_owner_avatar()[0],
                name="OwnerAvatar",
                value=new_system_properties.get_owner_avatar()[1])

        properties = properties.rstrip(",")
        if len(properties) > 0:
            payload = payload_template.format(properties=properties)
            message = create_socket_message("upd_sys_prop_1", "AdminComponent", "SET_PROPERTIES_BY_ID", payload)
            send_all(self.socket, message)
            return True
        return False

    def read_properties_by_group(self, group_name):
        payload = '{"PropertyName":"","GroupId":0,"GroupName":"' + group_name + '","Properties":null}'
        get_property_message = \
            create_socket_message("get_props_1", "AdminComponent", "GET_GROUP_PROPERTIES", payload)
        resp = send_all(self.socket, get_property_message)

        resp_json = json.loads(resp)
        resp_json["payload"] = base64.b64decode(resp_json["payload"]).decode('utf-8')
        payload = json.loads(resp_json["payload"])
        print(resp_json["payload"])
        return payload
