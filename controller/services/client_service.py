from controller.services.base_service import BaseService
from controller.services.messaging.MessageCreator import MessageCreator


class ClientService(BaseService):
    def __init__(self, network):
        super().__init__(network)

    def request_all_remote_systems(self) -> None:
        get_systems_message = \
            MessageCreator.create_socket_message("get_all_systems", "AddressBookComponent",
                                                 "GET_ALL_ENTRIES", "")
        self._network.send_bytes(get_systems_message)

    def add_new_remote_system(self, new_remote_system) -> None:
        payload = '{"SystemName":"'+new_remote_system.SystemName+'","IpAddress":"'+new_remote_system.IpAddress+('",' 
                  '"UserId":"')+new_remote_system.UserId+'", "UserName":"'+new_remote_system.UserName+('", '
                  '"Password":"'+new_remote_system.Password+'"}')

        add_system_message = MessageCreator.create_socket_message(
            "add_system", "AddressBookComponent", "ADD_ENTRY", payload)
        self._network.send_bytes(add_system_message)

    def delete_remote_system(self, _id) -> None:
        payload = '{"AddressBookId":'+str(_id)+'}'

        delete_system_message = MessageCreator.create_socket_message(
            "delete_system", "AddressBookComponent", "REMOVE_ENTRY", payload)
        self._network.send_bytes(delete_system_message)

