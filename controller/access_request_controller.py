import json

from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from model.registration_form_model import RegistrationFormModel
from utils.utilities import decode_and_parse


# todo:
#  -need to keep request form window open until either cancel is hit or a good response on submit
#  -add model to track submission status and error message(s)
#  -model to emit signal on error (display error(s) on form)
#  -model to emit signal on success (hides window)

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

    def received_access_request_form(self, resp):
        resp = resp.decode("utf-8")
        print("received access request form: ", resp)

        resp = json.loads(resp)
        payload = resp["payload"]
        payload = decode_and_parse(payload)
        self.__form_model.contents = payload

    def request_access(self):
        self.__access_request_service.send_request_access()

    def submit_access_request(self, name_value_tuples_list):
        self.__access_request_service.send_access_request_form(name_value_tuples_list)

    @property
    def registration_form_model(self) -> RegistrationFormModel:
        return self.__form_model
