# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import json
import logging

from PyQt6.QtCore import QObject, pyqtSignal

from controller.data_transfer_objects.welcome_model import WelcomeAssetBuilder
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.services.network_service import NetworkService
from controller.services.session.remote_session import RemoteSession
from controller.services.session.session_factory import SessionFactory
from controller.services.welcome_service import WelcomeService
from utils.utilities import decode_and_parse, decode, decode_error_text


logger = logging.getLogger(__name__)
FEED_ACTIONS = ("GET_WELCOME_FEED", "ADD_FEED_CARD", "UPDATE_FEED_CARD", "DELETE_FEED_CARD",
                "COMMENT_ON_FEED_CARD", "UPDATE_FEED_COMMENT", "DELETE_FEED_COMMENT", "REACT_TO_FEED_CARD",
                "REACT_TO_FEED_COMMENT")
WELCOME_WRITES = ("ADD_WELCOME_ENTRY", "UPDATE_WELCOME_ENTRY", "REMOVE_WELCOME_ENTRY")


# Request ids the admin property screens use for edits to the "properties" and "system" groups; an OK response
# to any of these means the cached {{placeholder}} values may be stale.
PLACEHOLDER_PROPERTY_EDITS = (
    ("add_prop", "CREATE_NAMED_PROPERTIES"),
    ("chg_prop", "SET_PROPERTIES_BY_ID"),
    ("del_prop_1", "DELETE_NAMED_PROPERTIES"),
    ("upd_sys_prop_1", "SET_PROPERTIES_BY_ID"),
)


class WelcomeController(QObject):
    feed_response = pyqtSignal(str, object, str)
    welcome_write_failed = pyqtSignal(str, str)

    """
    Initializes the WelcomeController.  There is no need to also call register_session with the same network as the
    passed service object(s).  These will get the listeners by default.
    """
    def __init__(self, welcome_service: WelcomeService):
        super().__init__()
        self.welcome_service = welcome_service
        # Sessions whose server predates GET_ALL_WELCOME_TEMPLATES: the editor falls back to the live entries.
        self.__template_fallback_sessions: set[str] = set()
        self.__registered_networks: list[NetworkService] = []
        self.__register_listeners(welcome_service.network)  # add listeners to the default network connection

    def __register_listeners(self, network: NetworkService) -> None:
        # Registering twice on one connection (e.g. the local session's welcome view) would handle every
        # welcome response twice.
        if any(registered is network for registered in self.__registered_networks):
            return
        self.__registered_networks.append(network)
        for action in FEED_ACTIONS:
            network.add_message_listener(
                MessageMatcherBuilder(False).having("targetAction", action).build(), self.received_feed_response)
        for action in WELCOME_WRITES:
            network.add_message_listener(
                MessageMatcherBuilder(False).having("targetAction", action).build(), self.received_welcome_write)
        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "GET_ALL_WELCOME_ENTRIES")
            .build(),
            self.received_asset_response)

        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "GET_WELCOME_ENTRY")
            .build(),
            self.received_asset_response)

        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "GET_ALL_WELCOME_TEMPLATES")
            .build(),
            self.received_template_response)

        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "GET_WELCOME_PLACEHOLDERS")
            .build(),
            self.received_placeholder_response)

        for request_id, action in PLACEHOLDER_PROPERTY_EDITS:
            network.add_message_listener(
                MessageMatcherBuilder(False)
                .having("requestId", request_id)
                .having("responseCode", "OK")
                .having("targetAction", action)
                .build(),
                lambda _resp, net=network: self.placeholder_properties_changed(net))

        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("responseCode", "OK")
            .having("targetAction", "ADD_WELCOME_ENTRY")
            .build(),
            self.get_welcome_assets_when_updated)

        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("responseCode", "OK")
            .having("targetAction", "UPDATE_WELCOME_ENTRY")
            .build(),
            self.get_welcome_assets_when_updated)

        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("responseCode", "OK")
            .having("targetAction", "REMOVE_WELCOME_ENTRY")
            .build(),
            self.get_welcome_assets_when_updated)

    """
    Because multiple sessions use this controller, the controller cannot only listen to the session passed in its 
    initialization.  Each new session will need to call this method to add listeners to its network connection.
    """
    def register_session(self, session: RemoteSession) -> None:
        print("-=[ Adding welcome_controller listeners to session ", session.id, " ]=-")
        self.__register_listeners(session.network)

    def get_all_welcome_assets(self, session_id: str) -> None:
        self.welcome_service.get_all_welcome_assets(session_id)

    def request_feed(self, session_id: str, request_id: str, action: str, payload: dict) -> None:
        self.welcome_service.request_feed(session_id, request_id, action, payload)

    @staticmethod
    def response_error(response) -> str:
        return (response.get("errorMessage") or decode_error_text(response.get("payload"))
                or response.get("responseCode") or "Request failed.")

    def received_feed_response(self, raw) -> None:
        response = json.loads(raw)
        try:
            feed = decode_and_parse(response.get("payload")) if response.get("responseCode") == "OK" else None
        except ValueError:
            feed = None
        error = ""
        if not isinstance(feed, dict) or not isinstance(feed.get("cards"), list):
            error = ("Invalid Welcome feed response." if response.get("responseCode") == "OK"
                     else self.response_error(response))
            logger.warning("Welcome feed action %s failed: %s", response.get("targetAction"),
                           response.get("responseCode"))
        self.feed_response.emit(response["requestId"], feed, error)

    def received_welcome_write(self, raw) -> None:
        response = json.loads(raw)
        if response.get("responseCode") != "OK":
            self.welcome_write_failed.emit(response["requestId"], self.response_error(response))

    def get_all_welcome_templates(self, session_id: str) -> None:
        self.welcome_service.get_all_welcome_templates(session_id)

    def get_welcome_placeholders(self, session_id: str, force: bool = False) -> None:
        """Request placeholder values only when not already cached (or when forced)."""
        session = SessionFactory.instance().get_session(session_id)
        if session is None:
            return
        if force or not session.welcome_placeholder_model.loaded:
            self.welcome_service.get_welcome_placeholders(session_id)

    def placeholder_properties_changed(self, network: NetworkService) -> None:
        """A properties/system property edit succeeded: drop cached values and refresh what is in use."""
        for session_id, session in list(SessionFactory.instance().all_sessions.items()):
            if session.network is not network:
                continue
            placeholders = session.welcome_placeholder_model
            was_loaded = placeholders.loaded
            placeholders.invalidate()
            if was_loaded:
                self.get_welcome_placeholders(session_id, force=True)
            if session.welcome_asset_model.contents:
                self.get_all_welcome_assets(session_id)

    def get_welcome_asset(self, session_id: str, id_: str, sequence: str) -> None:
        self.welcome_service.get_single_welcome_asset(session_id, id_, sequence)

    def insert_welcome_asset(self, session_id: str, sequence: str, content_type: str, content: str) -> None:
        self.welcome_service.insert_welcome_asset(session_id, sequence, content_type, content)

    def update_welcome_asset(self, session_id: str, id_: str, sequence: str, content_type: str, content: str) -> None:
        self.welcome_service.update_welcome_asset(session_id, id_, sequence, content_type, content)

    def delete_welcome_asset(self, session_id: str, id_: str) -> None:
        self.welcome_service.delete_single_welcome_asset(session_id, id_)

    def get_welcome_assets_when_updated(self, resp):
        resp = resp.decode("utf-8")
        resp = json.loads(resp)
        self.get_all_welcome_assets(resp["requestId"])
        self.get_all_welcome_templates(resp["requestId"])

    # This can be called from multiple sessions.  All models must be placed into each remote_session object.  When updated,
    # retrieve the session by id, and set the model.
    # [{"Id":1,"Sequence":1,"ContentType":1,"Content":"Electric Gypsy"},{"Id":2,"Sequence":2,"ContentType":1,"Content":"System Info"}]
    def received_asset_response(self, resp) -> None:
        resp = json.loads(resp)
        session = SessionFactory.instance().get_session(resp["requestId"])
        if session is not None:
            assets = self.__parse_assets(resp)
            session.welcome_asset_model.contents = assets
            if resp["requestId"] in self.__template_fallback_sessions:
                session.welcome_template_model.contents = list(assets)

    def received_template_response(self, resp) -> None:
        resp = json.loads(resp)
        session_id = resp["requestId"]
        session = SessionFactory.instance().get_session(session_id)
        if session is None:
            return
        if resp.get("responseCode") != "OK":
            print(f"GET_ALL_WELCOME_TEMPLATES failed ({resp.get('responseCode')}); "
                  f"falling back to GET_ALL_WELCOME_ENTRIES. Server 0.25.0+ is required for placeholders.")
            self.__template_fallback_sessions.add(session_id)
            self.get_all_welcome_assets(session_id)
            return
        self.__template_fallback_sessions.discard(session_id)
        session.welcome_template_model.contents = self.__parse_assets(resp)

    def received_placeholder_response(self, resp) -> None:
        resp = json.loads(resp)
        session = SessionFactory.instance().get_session(resp["requestId"])
        if session is None:
            return
        payload = decode_and_parse(resp.get("payload")) if resp.get("responseCode") == "OK" else None
        if not isinstance(payload, dict):
            print(f"GET_WELCOME_PLACEHOLDERS failed ({resp.get('responseCode')}); server 0.25.0+ is required.")
            session.welcome_placeholder_model.set_unavailable()
            return
        session.welcome_placeholder_model.contents = {str(k): "" if v is None else str(v) for k, v in payload.items()}

    @staticmethod
    def __parse_assets(resp) -> list:
        payload = decode_and_parse(resp["payload"]) if resp.get("responseCode", "OK") == "OK" else None
        if not isinstance(payload, list):
            payload = None
        welcome_assets = []
        if payload is not None:
            for i in range(len(payload)):
                asset = ((WelcomeAssetBuilder()
                    .with_id(str(payload[i]["id"]))
                    .with_sequence(payload[i]["sequence"])
                    .with_content_type(payload[i]["contentType"])
                    .with_content(decode(payload[i]["content"])))
                    .build())
                welcome_assets.append(asset)
            print(f"Received {len(welcome_assets)} welcome asset(s) for {resp['targetAction']}")
        return welcome_assets

