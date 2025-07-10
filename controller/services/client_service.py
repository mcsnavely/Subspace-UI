from controller.services.base_service import BaseService
from controller.services.messaging.MessageCreator import MessageCreator


class ClientService(BaseService):
    def __init__(self, network):
        super().__init__(network)

    def request_all_remote_systems(self) -> None:
        get_systems_message = \
            MessageCreator.create_socket_message("get_all_systems", "AddressBookComponent",
                                                 "GET_ALL_ENTRIES", "")
        self._local_network.send_bytes(get_systems_message)

    def add_new_remote_system(self, new_remote_system) -> None:
        payload = '{"systemName":"' + new_remote_system.SystemName + '","ipAddress":"' + new_remote_system.IpAddress + (
            '",'
            '"userId":"') + new_remote_system.UserId + '", "username":"' + new_remote_system.UserName + ('", '
                                                                                                         '"password":"' + new_remote_system.Password + '"}')

        add_system_message = MessageCreator.create_socket_message(
            "add_system", "AddressBookComponent", "ADD_ENTRY", payload)
        self._local_network.send_bytes(add_system_message)

    def delete_remote_system(self, _id) -> None:
        payload = '{"addressBookId":' + str(_id) + '}'

        delete_system_message = MessageCreator.create_socket_message(
            "delete_system", "AddressBookComponent", "REMOVE_ENTRY", payload)
        self._local_network.send_bytes(delete_system_message)

    def update_remote_system(self, updated_remote_system) -> None:
        payload = ('{"remoteLoginId":' + str(updated_remote_system.RemoteLoginId) +
                   ',"addressBookId":' + str(updated_remote_system.AddressBookId) +
                   ',"systemName":"' + updated_remote_system.SystemName +
                   '","ipAddress":"' + updated_remote_system.IpAddress + ('",'
                                                                          '"userId":"') + updated_remote_system.UserId +
                   '", "userName":"' + updated_remote_system.UserName + ('", '
                                                                         '"password":"' + updated_remote_system.Password + '"}'))

        update_system_message = MessageCreator.create_socket_message(
            "update_system", "AddressBookComponent", "UPDATE_ENTRY", payload)
        self._local_network.send_bytes(update_system_message)

    def send_search_request(self, search_for) -> None:
        payload = ('{"originIpAddress":"192.168.0.0.1","originSystemName":"Electric Gypsy","currentDepth":0,"maxDepth":6,'
                   '"searchTerms":["'+search_for+'"]}')

        search_message = MessageCreator.create_socket_message(
            "system_search", "SixDegreesComponent", "FIND_USER", payload)
        self._local_network.send_bytes(search_message)

    def get_updated_search_results(self) -> None:
        search_message = MessageCreator.create_socket_message_extended("",
                                                                       "system_search", "SixDegreesComponent",
                                                                       "FIND_USER_RESPONSE", "")
        self._local_network.send_bytes(search_message)
