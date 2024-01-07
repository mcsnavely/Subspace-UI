from controller.services.base_service import BaseService
from controller.services.messaging.MessageCreator import MessageCreator
from controller.services.session.session_factory import SessionFactory


class AccessRequestService(BaseService):

    def __init__(self, network):
        super().__init__(network)

    def send_request_access(self, session_id: str) -> None:
        access_request_message = \
            MessageCreator.create_socket_message("access_req", "AdminComponent", "REQUEST_REGISTRATION_FORM", "")
        SessionFactory.instance().get_session(session_id).network.send_bytes(access_request_message)

    # FIXME: I had to hard code the user id to 8 in the golang server.  NEED to MAKE THAT A PROPERTY IN GO SERVER!!!!!

    def send_access_request_form(self, session_id: str, name_value_tuples_list):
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
        SessionFactory.instance().get_session(session_id).network.send_bytes(form_message)

