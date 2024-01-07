import json

from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.services.session.session_factory import SessionFactory
from model.registration_form_model import RegistrationFormModel
from utils.utilities import decode_and_parse



"""
A new controller with a new model must be created PER new remote system UI (i.e. tab).  Only the new UI components 
related to the new remote system connection should listen to the model that will be dedicated to the remote system.
This is the purpose of the clone method.  Access Request has been modified to use this approach.      
"""


class AccessRequestController:
    def __init__(self, access_request_service):
        self.__access_request_service = access_request_service
        self.__form_model = RegistrationFormModel()

    # Create a clone so it can hold a different model than the original.
    def clone(self):
        dupe = AccessRequestController(self.__access_request_service)
        return dupe

    def received_access_request_form(self, resp):
        resp = resp.decode("utf-8")
        print("received access request form: ", resp)

        resp = json.loads(resp)
        payload = resp["payload"]
        payload = decode_and_parse(payload)
        self.__form_model.contents = payload

    def received_access_request_form_response(self, resp):
        resp = resp.decode("utf-8")
        print("received access request form response: ", resp)

        resp = json.loads(resp)
        if resp["responseCode"] == 0:
            print("good response code")
            self.registration_form_model.is_accepted = True
        else:
            print("error response code")
            self.registration_form_model.error_message = resp["errorMessage"]
            self.registration_form_model.is_accepted = False

    def request_access(self, session_id: str) -> None:
        SessionFactory.instance().get_session(session_id).network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "REQUEST_REGISTRATION_FORM")
            .having("responseCode", 0)
            .build(),
            self.received_access_request_form, is_transient=True)

        self.__access_request_service.send_request_access(session_id)

    def submit_access_request(self, session_id: str, name_value_tuples_list):
        SessionFactory.instance().get_session(session_id).network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "PROCESS_REGISTRATION_FORM")
            .build(),
            self.received_access_request_form_response, is_transient=True)

        self.__access_request_service.send_access_request_form(session_id, name_value_tuples_list)

    @property
    def registration_form_model(self) -> RegistrationFormModel:
        return self.__form_model
