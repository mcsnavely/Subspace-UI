from controller.services.base_service import BaseService
from controller.services.messaging.MessageCreator import MessageCreator


class ClientService(BaseService):
    def __init__(self, network):
        super().__init__(network)

    def request_available_services(self, session_id, user_id) -> None:
        get_available_services_message = MessageCreator.create_get_available_services_message(session_id, user_id)
        self._network.send_bytes(get_available_services_message)

    def request_all_remote_systems(self) -> None:
        get_systems_message = \
            MessageCreator.create_socket_message("get_all_systems", "AddressBookComponent",
                                                 "GET_ALL_ENTRIES", "")
        self._network.send_bytes(get_systems_message)

    def add_new_remote_system(self, new_remote_system) -> None:
        payload = '{"SystemName":"' + new_remote_system.SystemName + '","IpAddress":"' + new_remote_system.IpAddress + (
            '",'
            '"UserId":"') + new_remote_system.UserId + '", "UserName":"' + new_remote_system.UserName + ('", '
                                                                                                         '"Password":"' + new_remote_system.Password + '"}')

        add_system_message = MessageCreator.create_socket_message(
            "add_system", "AddressBookComponent", "ADD_ENTRY", payload)
        self._network.send_bytes(add_system_message)

    def delete_remote_system(self, _id) -> None:
        payload = '{"AddressBookId":' + str(_id) + '}'

        delete_system_message = MessageCreator.create_socket_message(
            "delete_system", "AddressBookComponent", "REMOVE_ENTRY", payload)
        self._network.send_bytes(delete_system_message)

    def update_remote_system(self, updated_remote_system) -> None:
        payload = ('{"RemoteLoginId":' + str(updated_remote_system.RemoteLoginId) +
                   ',"AddressBookId":' + str(updated_remote_system.AddressBookId) +
                   ',"SystemName":"' + updated_remote_system.SystemName +
                   '","IpAddress":"' + updated_remote_system.IpAddress + ('",'
                                                                          '"UserId":"') + updated_remote_system.UserId +
                   '", "UserName":"' + updated_remote_system.UserName + ('", '
                                                                         '"Password":"' + updated_remote_system.Password + '"}'))

        update_system_message = MessageCreator.create_socket_message(
            "update_system", "AddressBookComponent", "UPDATE_ENTRY", payload)
        self._network.send_bytes(update_system_message)

    def send_search_request(self, search_for) -> None:
        payload = ('{"OriginIpAddress":"192.168.0.0.1","OriginSystemName":"Electric Gypsy","CurrentDepth":0,"MaxDepth":6,'
                   '"SearchTerms":["'+search_for+'"]}')

        search_message = MessageCreator.create_socket_message(
            "system_search", "SixDegreesComponent", "FIND_USER", payload)
        self._network.send_bytes(search_message)

    def get_updated_search_results(self) -> None:
        search_message = MessageCreator.create_socket_message_extended("",
                                                                       "system_search", "SixDegreesComponent",
                                                                       "FIND_USER_RESPONSE", "")
        self._network.send_bytes(search_message)
