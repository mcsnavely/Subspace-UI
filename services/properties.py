import base64
import json

from messaging.messages import create_socket_message, send_all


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

    def send_add_user(self, new_user):
        payload = '{"PropertyName":"","GroupId":0,"GroupName":"Testing","Properties":[{' \
                  '"Id":0,"Name":"' + new_user.FirstName + "." + new_user.LastName + '","GroupId":4,"GroupName":"","Value":"' + \
                  base64.b64encode(json.dumps(new_user, default=lambda obj: obj.__dict__).encode("utf-8")) \
                      .decode("utf-8") + '"}]}'

        add_user_message = \
            create_socket_message("add_user_1", "AdminComponent", "CREATE_NAMED_PROPERTIES", payload)
        send_all(self.socket, add_user_message)

    def send_update_user(self, updated_user):
        payload = '{"PropertyName":"","GroupId":0,"GroupName":"Testing","Properties":[{' \
                  '"Id":' + updated_user.Id + ',"Name":"' + updated_user.FirstName + "." + updated_user.LastName + \
                  '","GroupId":4,"GroupName":"","Value":"' + \
                  base64.b64encode(json.dumps(updated_user, default=lambda obj: obj.__dict__).encode("utf-8")) \
                      .decode("utf-8") + '"}]}'

        update_user_message = create_socket_message("update_user_1", "AdminComponent", "SET_PROPERTIES_BY_ID", payload)
        send_all(self.socket, update_user_message)

    def send_delete_user(self, name):
        payload = '{"PropertyName":"","GroupId":4,"GroupName":"","Properties":[{' \
                  '"Id":0,"Name":"' + name + '","GroupId":0,"GroupName":"","Value":""}]}'
        del_user_message = create_socket_message("del_user_1", "AdminComponent", "DELETE_NAMED_PROPERTIES", payload)
        send_all(self.socket, del_user_message)

    def send_add_role(self, new_role):
        payload = '{"PropertyName":"","GroupId":0,"GroupName":"Testing","Properties":[{' \
                  '"Id":0,"Name":"' + new_role.Name + '","GroupId":5,"GroupName":"","Value":"' + \
                  base64.b64encode(json.dumps(new_role, default=lambda obj: obj.__dict__).encode("utf-8")) \
                      .decode("utf-8") + '"}]}'

        add_role_message = \
            create_socket_message("add_role_1", "AdminComponent", "CREATE_NAMED_PROPERTIES", payload)
        send_all(self.socket, add_role_message)

    def send_update_role(self, updated_role):
        payload = '{"PropertyName":"","GroupId":0,"GroupName":"Testing","Properties":[{' \
                  '"Id":' + updated_role.Id + ',"Name":"' + updated_role.Name + \
                  '","GroupId":5,"GroupName":"","Value":"' + \
                  base64.b64encode(json.dumps(updated_role, default=lambda obj: obj.__dict__).encode("utf-8")) \
                      .decode("utf-8") + '"}]}'

        update_role_message = create_socket_message("update_role_1", "AdminComponent", "SET_PROPERTIES_BY_ID", payload)
        send_all(self.socket, update_role_message)

    def send_delete_role(self, name):
        payload = '{"PropertyName":"","GroupId":5,"GroupName":"","Properties":[{' \
                  '"Id":0,"Name":"' + name + '","GroupId":0,"GroupName":"","Value":""}]}'
        del_role_message = create_socket_message("del_role_1", "AdminComponent", "DELETE_NAMED_PROPERTIES", payload)
        send_all(self.socket, del_role_message)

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
