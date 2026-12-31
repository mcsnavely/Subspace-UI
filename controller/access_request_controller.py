# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import json

from controller.services.access_request_service import AccessRequestService
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.services.network_service import NetworkService
from controller.services.session.remote_session import RemoteSession
from controller.services.session.session_factory import SessionFactory
from utils.utilities import decode_and_parse, decode_error_text

"""
A new controller with a new model must be created PER new remote system UI (i.e. tab).  Only the new UI components 
related to the new remote system connection should listen to the model that will be dedicated to the remote system.
This is the purpose of the clone method.  Access Request has been modified to use this approach.      
"""


class AccessRequestController:
    def __init__(self, access_request_service: AccessRequestService):
        self.__access_request_service = access_request_service

    def __register_listeners(self, network: NetworkService) -> None:
        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "REQUEST_REGISTRATION_FORM")
            .having("responseCode", "OK")
            .build(),
            self.received_access_request_form)

        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "PROCESS_REGISTRATION_FORM")
            .build(),
            self.received_access_request_form_response)

    """
    Because multiple sessions use this controller, the controller cannot only listen to the session passed in its 
    initialization.  Each new session will need to call this method to add listeners to its network connection.
    """

    def register_session(self, session: RemoteSession) -> None:
        print("-=[ Adding welcome_controller listeners to session ", session.id, " ]=-")
        self.__register_listeners(session.network)

    # Create a clone so it can hold a different model than the original.
    def clone(self):
        dupe = AccessRequestController(self.__access_request_service)
        return dupe

    def received_access_request_form(self, resp):
        resp = resp.decode("utf-8")

        resp = json.loads(resp)
        session_id = resp["requestId"]
        session = SessionFactory.instance().get_session(session_id)

        payload = resp["payload"]
        payload = decode_and_parse(payload)
        session.registration_form_model.contents = payload

    def received_access_request_form_response(self, resp):
        resp = resp.decode("utf-8")

        resp = json.loads(resp)
        session_id = resp["requestId"]
        session = SessionFactory.instance().get_session(session_id)

        if resp["responseCode"] == "OK":
            session.registration_form_model.is_accepted = True
        else:
            session.registration_form_model.error_message = decode_error_text(resp["payload"])
            session.registration_form_model.is_accepted = False

    def request_access(self, session_id: str) -> None:
        self.__access_request_service.send_request_access(session_id)

    def submit_access_request(self, session_id: str, name_value_tuples_list):
        self.__access_request_service.send_access_request_form(session_id, name_value_tuples_list)
