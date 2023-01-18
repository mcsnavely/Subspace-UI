import json

from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from model.registration_form_model import RegistrationFormModel
from utils.utilities import decode_and_parse


class AccessRequestController:
    def __init__(self, access_request_service):
        self.__access_request_service = access_request_service
        self.__form_model = RegistrationFormModel()

        self.__access_request_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "REQUEST_REGISTRATION_FORM")
            .having("responseCode", 0)
            .build(),
            self.received_access_request_form)

        self.__access_request_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "PROCESS_REGISTRATION_FORM")
            .build(),
            self.received_access_request_form_response)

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

    def request_access(self):
        self.__access_request_service.send_request_access()

    def submit_access_request(self, name_value_tuples_list):
        self.__access_request_service.send_access_request_form(name_value_tuples_list)

    @property
    def registration_form_model(self) -> RegistrationFormModel:
        return self.__form_model
