from controller.services.base_service import BaseService
from controller.services.messaging.MessageCreator import MessageCreator


class AccessRequestService(BaseService):

    def __init__(self, network):
        super().__init__(network)

    def send_request_access(self):
        access_request_message = \
            MessageCreator.create_socket_message("access_req", "AdminComponent", "REQUEST_REGISTRATION_FORM", "")
        self._network.send_bytes(access_request_message)


    # FIXME: I had to hard code the user id to 8 in the golang server.  NEED to MAKE THAT A PROPERTY IN GO SERVER!!!!!

    def send_access_request_form(self, name_value_tuples_list):
        i = 0
        last_index = len(name_value_tuples_list) - 1
        payload = r'{"Form":{"Fields":['
        for pair in name_value_tuples_list:
            payload += r'{"Name":"'+pair[0]+'","Value":"'+pair[1]+'","Type":'+str(pair[2])+',"Pattern":"'+pair[3]+'"}'
            if i < last_index:
                payload += r","
            i += 1
        payload += r']}}'

        payload = payload.replace("\\", "\\\\")

        print(payload)
        form_message = MessageCreator.create_socket_message("submit_access_request", "AdminComponent",
                                                            "PROCESS_REGISTRATION_FORM", payload)
        self._network.send_bytes(form_message)
