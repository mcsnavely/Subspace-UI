from controller.services.base_service import BaseService
from controller.services.messaging.MessageCreator import MessageCreator


class AccessRequestService(BaseService):

    def __init__(self, network):
        super().__init__(network)

    def send_request_access(self):
        access_request_message = \
            MessageCreator.create_socket_message("access_req", "AdminComponent", "REQUEST_REGISTRATION_FORM", "")
        self._network.send_bytes(access_request_message)
