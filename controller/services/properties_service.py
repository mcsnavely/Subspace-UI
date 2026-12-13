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

    def send_add_role(self, new_role, group_id=None):
        self._send_property("add_role_1", "CREATE_NAMED_PROPERTIES", "roles", group_id, 0,
                            new_role.name, self._encode_json(new_role))

    def send_update_role(self, updated_role, group_id=None):
        self._send_property("update_role_1", "SET_PROPERTIES_BY_ID", "roles", group_id, int(updated_role.id),
                            updated_role.name, self._encode_json(updated_role))

    def send_delete_role(self, name, group_id: int):
        self._send_delete_by_name("del_role_1", "roles", group_id, name)

    def send_add_property(self, name, value, group_id=None):
        self._send_property("add_prop", "CREATE_NAMED_PROPERTIES", "properties", group_id, 0, name, value)

    def send_delete_property(self, name, group_id: int):
        self._send_delete_by_name("del_prop_1", "properties", group_id, name)

    def send_update_property(self, prop_id, name, value, group_id=None):
        self._send_property("chg_prop", "SET_PROPERTIES_BY_ID", "properties", group_id, int(prop_id), name, value)

    def send_accepted_user_role(self, prop_id, role_id, group_id=None):
        action = "SET_PROPERTIES_BY_ID" if prop_id else "CREATE_NAMED_PROPERTIES"
        self._send_property("accepted_user_role", action, "properties", group_id, prop_id or 0,
                            "AcceptedUserRole", role_id)

    def send_add_plugin(self, name, version, key, description, group_id=None):
        plugin_data = {"version": version, "key": key, "description": description}
        self._send_property("add_plugin_1", "CREATE_NAMED_PROPERTIES", "plugins", group_id, 0,
                            name, self._encode_json(plugin_data))

    def send_delete_plugin(self, name, group_id: int):
        self._send_delete_by_name("del_plugin_1", "plugins", group_id, name)

    def send_update_plugin(self, plugin_id, name, version, key, description, group_id=None):
        plugin_data = {"version": version, "key": key, "description": description}
        self._send_property("chg_plugin_1", "SET_PROPERTIES_BY_ID", "plugins", group_id, int(plugin_id),
                            name, self._encode_json(plugin_data))

    @staticmethod
    def _is_group_id(group_id) -> bool:
        return type(group_id) is int and group_id > 0

    @staticmethod
    def _encode_json(value) -> str:
        return base64.b64encode(json.dumps(value, default=lambda obj: obj.__dict__).encode("utf-8")).decode("ascii")

    def _send_property(self, request_id, action, group_name, group_id, prop_id: int, name, value):
        # Without a loaded ID (e.g. an empty group), the server resolves the group by name.
        resolved_group_id = group_id if self._is_group_id(group_id) else 0
        payload = json.dumps({
            "propertyName": "", "groupId": resolved_group_id, "groupName": group_name,
            "properties": [{
                "id": prop_id, "name": name,
                "groupId": resolved_group_id, "groupName": group_name, "value": value,
            }],
        })
        message = MessageCreator.create_socket_message(request_id, "AdminComponent", action, payload)
        logger = logging.getLogger(__name__)
        logger.info("Sending %s for property group %s (id %s)", action, group_name, resolved_group_id or "by name")
        self._local_network.send_bytes(message)
        logger.info("%s sent for property group %s; awaiting server confirmation", action, group_name)

    def _send_delete_by_name(self, request_id, group_name, group_id: int, name):
        if not self._is_group_id(group_id):
            raise ValueError(f"A loaded {group_name} property-group ID is required.")
        payload = json.dumps({
            "propertyName": "", "groupId": group_id, "groupName": group_name,
            "properties": [{"id": 0, "name": name, "groupId": group_id, "groupName": group_name, "value": ""}],
        })
        message = MessageCreator.create_socket_message(request_id, "AdminComponent", "DELETE_NAMED_PROPERTIES", payload)
        logger = logging.getLogger(__name__)
        logger.info("Sending delete from property group %s (id %s)", group_name, group_id)
        self._local_network.send_bytes(message)
        logger.info("Delete sent for property group %s; awaiting server confirmation", group_name)

    def send_add_user(self, new_user, group_id: int):
        self._send_user("add_user_1", "CREATE_NAMED_PROPERTIES", new_user, group_id)

    def send_update_user(self, updated_user, group_id: int):
        self._send_user("update_user_1", "SET_PROPERTIES_BY_ID", updated_user, group_id)

    def _send_user(self, request_id, action, user, group_id: int):
        if not self._is_group_id(group_id):
            raise ValueError("A loaded users property-group ID is required.")
        payload = json.dumps({
            "propertyName": "", "groupId": group_id, "groupName": "users",
            "properties": [{
                "id": int(user.id) if action == "SET_PROPERTIES_BY_ID" else 0,
                "name": user.firstName + "." + user.lastName,
                "groupId": group_id, "groupName": "users",
                "value": self._encode_json(user.__dict__),
            }],
        })
        message = MessageCreator.create_socket_message(request_id, "AdminComponent", action, payload)
        logger = logging.getLogger(__name__)
        logger.info("Sending user %s for property group %s", action, group_id)
        self._local_network.send_bytes(message)
        logger.info("User save sent; awaiting server confirmation")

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
