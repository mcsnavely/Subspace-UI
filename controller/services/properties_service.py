import base64
import json
import logging

from controller.services.base_service import BaseService
from controller.data_transfer_objects.system_properties import SystemProperties
from controller.services.messaging.MessageCreator import MessageCreator


class PropertiesService(BaseService):

    def __init__(self, network):
        super().__init__(network)

    def send_role_field_mappings(self, request_id, action, mappings=None):
        payload = "" if mappings is None else json.dumps({"roleFieldMappings": mappings})
        message = MessageCreator.create_socket_message(request_id, "AdminComponent", action, payload)
        self._local_network.send_bytes(message)

    def send_add_role(self, new_role):
        payload = '{"propertyName":"","groupId":0,"groupName":"Testing","properties":[{' \
                  '"id":0,"name":"' + new_role.name + '","groupId":5,"groupName":"","value":"' + \
                  base64.b64encode(json.dumps(new_role, default=lambda obj: obj.__dict__).encode("utf-8")) \
                      .decode("utf-8") + '"}]}'

        add_role_message = \
            MessageCreator.create_socket_message("add_role_1", "AdminComponent", "CREATE_NAMED_PROPERTIES", payload)
        self._local_network.send_bytes(add_role_message)

    def send_update_role(self, updated_role):
        payload = '{"propertyName":"","groupId":0,"groupName":"Testing","properties":[{' \
                  '"id":' + updated_role.id + ',"name":"' + updated_role.name + \
                  '","groupId":5,"groupName":"","value":"' + \
                  base64.b64encode(json.dumps(updated_role, default=lambda obj: obj.__dict__).encode("utf-8")) \
                      .decode("utf-8") + '"}]}'

        update_role_message = MessageCreator.create_socket_message("update_role_1", "AdminComponent", "SET_PROPERTIES_BY_ID", payload)
        self._local_network.send_bytes(update_role_message)

    def send_delete_role(self, name):
        payload = '{"propertyName":"","groupId":5,"groupName":"","properties":[{' \
                  '"id":0,"name":"' + name + '","groupId":0,"groupName":"","value":""}]}'
        del_role_message = MessageCreator.create_socket_message("del_role_1", "AdminComponent", "DELETE_NAMED_PROPERTIES", payload)
        self._local_network.send_bytes(del_role_message)

    def send_add_property(self, name, value):
        payload = '{"propertyName":"","groupId":0,"groupName":"Testing","properties":[{' \
                  '"id":0,"name":"' + name + '","groupId":1,"groupName":"","value":"' + value + '"}]}'
        add_property_message = MessageCreator.create_socket_message("add_prop", "AdminComponent", "CREATE_NAMED_PROPERTIES", payload)
        self._local_network.send_bytes(add_property_message)

    def send_delete_property(self, name):
        payload = '{"propertyName":"","groupId":1,"groupName":"Testing","properties":[{' \
                  '"id":0,"name":"' + name + '","groupId":0,"groupName":"","value":""}]}'
        del_property_message = MessageCreator.create_socket_message("del_prop_1", "AdminComponent", "DELETE_NAMED_PROPERTIES", payload)
        self._local_network.send_bytes(del_property_message)

    def send_update_property(self, prop_id, name, value):
        payload = '{"propertyName":"","groupId":0,"groupName":"properties","properties":[{' \
                  '"id":' + prop_id + ',"name":"' + name + '","groupId":1,"groupName":"","value":"' + value + '"}]}'
        chg_property_message = MessageCreator.create_socket_message("chg_prop", "AdminComponent", "SET_PROPERTIES_BY_ID", payload)
        self._local_network.send_bytes(chg_property_message)

    def send_add_plugin(self, name, version, key, description):
        plugin_data = {"version": version, "key": key, "description": description}
        payload = '{"propertyName":"","groupId":0,"groupName":"Testing","properties":[{' \
                  '"id":0,"name":"' + name + '","groupId":3,"groupName":"","value":"' + \
                  base64.b64encode(json.dumps(plugin_data).encode("utf-8")).decode("utf-8") + '"}]}'
        add_property_message = \
            MessageCreator.create_socket_message("add_plugin_1", "AdminComponent", "CREATE_NAMED_PROPERTIES", payload)
        self._local_network.send_bytes(add_property_message)

    def send_delete_plugin(self, name):
        payload = '{"propertyName":"","groupId":3,"groupName":"","properties":[{' \
                  '"id":0,"name":"' + name + '","groupId":0,"groupName":"","value":""}]}'
        del_property_message = MessageCreator.create_socket_message("del_plugin_1", "AdminComponent", "DELETE_NAMED_PROPERTIES", payload)
        self._local_network.send_bytes(del_property_message)

    def send_update_plugin(self, plugin_id, name, version, key, description):
        plugin_data = {"version": version, "key": key, "description": description}
        payload = '{"propertyName":"","groupId":0,"groupName":"Properties","properties":[{' \
                  '"id":' + plugin_id + ',"name":"' + name + '","groupId":3,"groupName":"","value":"' + \
                  base64.b64encode(json.dumps(plugin_data).encode("utf-8")).decode("utf-8") + '"}]}'

        chg_property_message = MessageCreator.create_socket_message("chg_plugin_1", "AdminComponent", "SET_PROPERTIES_BY_ID", payload)
        self._local_network.send_bytes(chg_property_message)

    def send_add_user(self, new_user):
        payload = '{"propertyName":"","groupId":0,"groupName":"Testing","properties":[{' \
                  '"id":0,"name":"' + new_user.firstName + "." + new_user.lastName + '","groupId":4,"groupName":"","value":"' + \
                  base64.b64encode(json.dumps(new_user, default=lambda obj: obj.__dict__).encode("utf-8")) \
                      .decode("utf-8") + '"}]}'

        add_user_message = \
            MessageCreator.create_socket_message("add_user_1", "AdminComponent", "CREATE_NAMED_PROPERTIES", payload)
        self._local_network.send_bytes(add_user_message)

    def send_update_user(self, updated_user):
        payload = '{"propertyName":"","groupId":0,"groupName":"Testing","properties":[{' \
                  '"id":' + updated_user.id + ',"name":"' + updated_user.firstName + "." + updated_user.lastName + \
                  '","groupId":4,"groupName":"","value":"' + \
                  base64.b64encode(json.dumps(updated_user, default=lambda obj: obj.__dict__).encode("utf-8")) \
                      .decode("utf-8") + '"}]}'

        update_user_message = MessageCreator.create_socket_message("update_user_1", "AdminComponent", "SET_PROPERTIES_BY_ID", payload)
        self._local_network.send_bytes(update_user_message)

    def send_delete_user(self, id):
        payload = '{"propertyName":"","groupId":0,"groupName":"","properties":[{' \
                  '"id":' + id + ',"name":"","groupId":0,"groupName":"","value":""}]}'
        del_user_message = MessageCreator.create_socket_message("del_user_1", "AdminComponent", "DELETE_PROPERTIES_BY_ID", payload)
        self._local_network.send_bytes(del_user_message)

    def send_update_system_info(self, old_system_properties, new_system_properties) -> bool:
        properties = []
        for name, getter in (("SystemName", SystemProperties.get_system_name),
                             ("SystemDescription", SystemProperties.get_description),
                             ("SystemInfo", SystemProperties.get_system_information),
                             ("OwnerName", SystemProperties.get_owner_name),
                             ("SystemBanner", SystemProperties.get_system_banner),
                             ("OwnerAvatar", SystemProperties.get_owner_avatar)):
            old_value = getter(old_system_properties)[1]
            item_id, new_value = getter(new_system_properties)
            if (old_value.strip() if old_value is not None else None) != (
                    new_value.strip() if new_value is not None else None):
                properties.append({
                    "id": item_id, "name": name, "groupId": old_system_properties.group_id,
                    "groupName": "system", "value": new_value,
                })
        if properties:
            if old_system_properties.group_id <= 0:
                raise ValueError("System properties have not loaded. Reconnect to the updated server and retry")
            payload = json.dumps({
                "propertyName": "", "groupId": old_system_properties.group_id,
                "groupName": "system", "properties": properties,
            })
            message = MessageCreator.create_socket_message("upd_sys_prop_1", "AdminComponent", "SET_PROPERTIES_BY_ID", payload)
            logger = logging.getLogger(__name__)
            logger.info("Sending %s system property update(s) for group %s",
                        len(properties), old_system_properties.group_id)
            self._local_network.send_bytes(message)
            logger.info("System property updates sent; awaiting server confirmation")
            return True
        return False

    def request_properties_by_group(self, group_name) -> None:
        payload = '{"propertyName":"","groupId":0,"groupName":"' + group_name + '","properties":null}'
        get_property_message = \
            MessageCreator.create_socket_message(group_name, "AdminComponent", "GET_GROUP_PROPERTIES", payload)
        self._local_network.send_bytes(get_property_message)
