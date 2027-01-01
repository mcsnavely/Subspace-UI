# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import json
import logging
from threading import Lock
from uuid import uuid4

from PyQt6.QtCore import QObject, pyqtSignal

from controller.data_transfer_objects.remote_system_dto import SystemBuilder
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.services.session.session_factory import SessionFactory
from model.avatars_model import AvatarsModel
from model.remote_systems_model import RemoteSystemsModel
from model.system_search_model import SystemSearchModel
from utils.utilities import decode_and_parse, decode_error_text

logger = logging.getLogger(__name__)


class ClientController(QObject):
    user_list_received = pyqtSignal(str, list)
    user_list_failed = pyqtSignal(str, str)
    user_status_changed = pyqtSignal(str)
    users_disconnected = pyqtSignal(str, dict)
    users_disconnect_failed = pyqtSignal(str, str)
    avatar_update_succeeded = pyqtSignal(str)
    avatar_update_failed = pyqtSignal(str, str)

    def __init__(self, client_service, use_encryption, message_container, plugin_runtime=None):
        super().__init__()
        self.plugin_runtime = plugin_runtime
        self.__client_service = client_service
        self.__use_encryption = use_encryption
        self.__message_container = message_container

        self.__remote_systems_model = RemoteSystemsModel()
        self.__search_model = SystemSearchModel()
        self.__user_list_sessions = set()
        self.__user_list_requests = {}
        self.__user_list_requests_lock = Lock()
        self.__avatar_sessions = set()
        self.__pending_avatars = {}
        self.__requested_avatar_ids = {}
        self.__avatars_model = AvatarsModel()

        self.__client_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "get_all_systems")
            .having("targetAction", "GET_ALL_ENTRIES")
            .build(),
            self.received_all_remote_systems)

        self.__client_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "add_system")
            .having("targetAction", "ADD_ENTRY")
            .having("responseCode", "OK")
            .build(),
            self.refresh_all_remote_systems)

        self.__client_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "delete_system")
            .having("targetAction", "REMOVE_ENTRY")
            .having("responseCode", "OK")
            .build(),
            self.refresh_all_remote_systems)

        self.__client_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "update_system")
            .having("targetAction", "UPDATE_ENTRY")
            .having("responseCode", "OK")
            .build(),
            self.refresh_all_remote_systems)

        self.__client_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "system_search")
            .having("targetAction", "FIND_USER")
            .having("responseCode", "OK")
            .build(),
            self.process_search_results)

        self.__client_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "system_search")   # needs to have a unique req id when sent, but will come back with original request id
            .having("targetAction", "FIND_USER_RESPONSE")
            .having("responseCode", "OK")
            .build(),
            self.process_updated_search_results)

    def clone(self):
        return ClientController(self.__client_service, self.__use_encryption, self.__message_container)

    def register_user_list_session(self, session) -> None:
        if session.id in self.__user_list_sessions:
            return
        self.__user_list_sessions.add(session.id)
        session.network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "GET_ALL_USERS_WITH_STATUS")
            .build(),
            lambda response: self.received_users_with_status(session.id, response, correlated=True))
        session.network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "DISCONNECT_USERS")
            .build(),
            lambda response: self.received_disconnect_users(session.id, response))
        session.network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("originator", "AdminComponent")
            .having("targetAction", "USER_STATUS_CHANGED")
            .having("processingKey", "no_reply")
            .build(),
            lambda response: self.user_status_changed.emit(session.id))

    @property
    def avatars_model(self) -> AvatarsModel:
        return self.__avatars_model

    def register_avatar_session(self, session) -> None:
        if session.id in self.__avatar_sessions:
            return
        self.__avatar_sessions.add(session.id)
        session.network.add_message_listener(
            MessageMatcherBuilder(False).having("targetAction", "GET_USER_AVATARS").build(),
            lambda response: self.received_user_avatars(session.id, response))
        session.network.add_message_listener(
            MessageMatcherBuilder(False).having("targetAction", "SET_USER_AVATAR").build(),
            lambda response: self.received_set_avatar(session.id, response))

    def __avatar_session(self, session_id: str):
        session = SessionFactory.instance().get_session(session_id)
        if session is None:
            raise RuntimeError("Cannot use avatars for an inactive session")
        self.register_avatar_session(session)
        return session

    def request_user_avatars(self, session_id: str, user_ids=None) -> None:
        self.__avatar_session(session_id)
        logger.info("Requesting avatars for session %s", session_id)
        self.__client_service.request_user_avatars(session_id, user_ids)
        self.__requested_avatar_ids.setdefault(session_id, []).append(list(user_ids) if user_ids else None)

    def set_user_avatar(self, session_id: str, avatar: str) -> None:
        self.__avatar_session(session_id)
        logger.info("Updating own avatar on session %s", session_id)
        self.__client_service.request_set_user_avatar(session_id, avatar)
        self.__pending_avatars[session_id] = avatar or None

    def received_user_avatars(self, session_id: str, response) -> None:
        try:
            response = json.loads(response)
            if response.get("responseCode") != "OK":
                logger.warning("Avatar list request failed on session %s: %s", session_id,
                               response.get("responseCode"))
                return
            avatars = decode_and_parse(response["payload"])
            if not isinstance(avatars, list):
                raise ValueError("Invalid avatar list")
            received = {entry["userId"]: entry.get("avatar") for entry in avatars}
            queue = self.__requested_avatar_ids.get(session_id)
            requested = queue.pop(0) if queue else None
            # The server omits users without an avatar, so requested users missing from the reply have none.
            cleared = requested if requested else self.__avatars_model.user_ids(session_id)
            self.__avatars_model.update(session_id, {**{int(user_id): None for user_id in cleared}, **received})
            logger.info("Received %d avatar(s) on session %s", len(avatars), session_id)
        except (ValueError, TypeError, KeyError, AttributeError, UnicodeError) as error:
            logger.warning("Unable to read avatar list on session %s: %s", session_id, error)

    def received_set_avatar(self, session_id: str, response) -> None:
        pending = self.__pending_avatars.pop(session_id, None)
        try:
            response = json.loads(response)
            code = response.get("responseCode")
            if code != "OK":
                message = decode_error_text(response.get("payload")) or code or "Request failed"
                logger.warning("Avatar update failed on session %s: %s", session_id, message)
                self.avatar_update_failed.emit(session_id, str(message))
                return
        except (ValueError, TypeError, AttributeError) as error:
            self.avatar_update_failed.emit(session_id, "Unable to read avatar response: {0}".format(error))
            return
        session = SessionFactory.instance().get_session(session_id)
        if session is not None and session.user_id not in (None, ""):
            self.__avatars_model.update(session_id, {session.user_id: pending})
        logger.info("Avatar updated on session %s", session_id)
        self.avatar_update_succeeded.emit(session_id)

    def get_all_users_with_status(self, session_id: str) -> None:
        request_id = str(uuid4())
        with self.__user_list_requests_lock:
            self.__user_list_requests[session_id] = request_id
        try:
            self.__client_service.request_all_users_with_status(session_id, request_id)
        except (OSError, RuntimeError, ValueError):
            with self.__user_list_requests_lock:
                if self.__user_list_requests.get(session_id) == request_id:
                    self.__user_list_requests.pop(session_id)
            raise

    def received_users_with_status(self, session_id: str, response, correlated=False) -> None:
        try:
            response = json.loads(response)
            if not isinstance(response, dict):
                raise ValueError("Invalid user list response")
            if correlated:
                with self.__user_list_requests_lock:
                    request_id = self.__user_list_requests.get(session_id)
                    if request_id is None or response.get("requestId") != request_id:
                        return
                    self.__user_list_requests.pop(session_id)
            if response.get("responseCode") != "OK":
                self.user_list_failed.emit(
                    session_id, response.get("errorMessage") or response.get("responseCode") or "Request failed")
                return
            users = decode_and_parse(response["payload"])
            if not isinstance(users, list) or any(
                    not isinstance(user, dict)
                    or not isinstance(user.get("username"), str)
                    or user.get("status") not in ("ONLINE", "OFFLINE")
                    or ("superAdmin" in user and not isinstance(user["superAdmin"], bool))
                    or any(user.get(field) is not None and not isinstance(user[field], str)
                           for field in ("lastConnectionDate", "lastIpAddress"))
                    for user in users):
                raise ValueError("Invalid user status list")
        except (ValueError, TypeError, KeyError, UnicodeError) as error:
            self.user_list_failed.emit(session_id, "Unable to read user list: {0}".format(error))
            return
        self.user_list_received.emit(session_id, users)

    def force_users_offline(self, session_id: str, user_ids, ban: bool = False) -> None:
        self.__client_service.request_disconnect_users(session_id, user_ids, ban)

    def received_disconnect_users(self, session_id: str, response) -> None:
        try:
            response = json.loads(response)
            if not isinstance(response, dict):
                raise ValueError("Invalid disconnect response")
            if response.get("responseCode") != "OK":
                message = response.get("errorMessage") or decode_error_text(response.get("payload")) \
                    or response.get("responseCode")
                if response.get("responseCode") == "NOT_AUTHORIZED":
                    message = "Only super admins can force users offline"
                self.users_disconnect_failed.emit(session_id, str(message or "Request failed"))
                return
            result = decode_and_parse(response["payload"])
            if not isinstance(result, dict):
                raise ValueError("Invalid disconnect result")
            result = {key: [int(user_id) for user_id in (result.get(key) or [])]
                      for key in ("disconnected", "banned", "notFound")}
        except (ValueError, TypeError, KeyError, UnicodeError) as error:
            self.users_disconnect_failed.emit(session_id, "Unable to read disconnect result: {0}".format(error))
            return
        self.users_disconnected.emit(session_id, result)
        self.get_all_users_with_status(session_id)

    def connect_to_remote(self, address, port, user_id, user_name, password, connected_callback=None,
                          failed_callback=None, lost_callback=None) -> str:
        # new connection creates a new remote session
        session_id = SessionFactory.instance().create_session(address, port, user_id, user_name, password, self.__use_encryption, self.__message_container)
        session = SessionFactory.instance().get_session(session_id)
        if connected_callback is not None:
            session.remote_system_connected.connect(lambda: connected_callback(session_id))
        if failed_callback is not None:
            session.remote_system_connection_failed.connect(lambda error: failed_callback(session_id, error))
        if lost_callback is not None:
            session.remote_system_connection_lost.connect(lambda error: lost_callback(session_id, error))
        try:
            session.connect()
        except Exception:
            SessionFactory.instance().destroy_session(session_id)
            raise
        return session_id

    def discard_remote_session(self, session_id):
        if SessionFactory.instance().get_session(session_id) is not None:
            SessionFactory.instance().destroy_session(session_id)

    def get_all_remote_systems(self):
        self.__client_service.request_all_remote_systems()

    def refresh_all_remote_systems(self, resp):
        self.__client_service.request_all_remote_systems()

    def received_all_remote_systems(self, resp):
        try:
            resp_json = json.loads(resp)
            code = resp_json["responseCode"]
            if code == "NOT_FOUND":
                self.__remote_systems_model.contents = {}
                return
            if code != "OK":
                logger.warning("Unable to refresh remote systems: server returned %s.", code)
                return
            payload = decode_and_parse(resp_json["payload"])
            if not isinstance(payload, list):
                raise ValueError("Remote systems response is not a list")
            systems = {}
            for entry in payload:
                system = SystemBuilder() \
                    .with_id(str(entry["addressBookId"])) \
                    .with_name(entry["systemName"]) \
                    .with_ip_address(entry["ipAddress"]) \
                    .with_remote_login_id(str(entry["remoteLoginId"])) \
                    .with_user_id(entry["userId"]) \
                    .with_user_name(entry["userName"]) \
                    .with_password(entry["password"]) \
                    .build()
                systems[system.addressBookId] = system
        except (ValueError, TypeError, KeyError, UnicodeError):
            logger.exception("Unable to read remote systems response.")
            return
        self.__remote_systems_model.contents = systems

    def add_remote_system(self, new_system):
        self.__client_service.add_new_remote_system(new_system)

    def delete_remote_system(self, _id):
        self.__client_service.delete_remote_system(_id)

    def update_remote_system(self, updated_system):
        self.__client_service.update_remote_system(updated_system)

    def send_search_request(self, search_string, origin_system_name):
        self.__client_service.send_search_request(search_string, origin_system_name)

    def process_updated_search_results(self, resp):
        self.process_search_results_common(resp, False)

    def process_search_results(self, resp):
        self.process_search_results_common(resp, True)

    def process_search_results_common(self, resp, is_final):
        resp = resp.decode("utf-8")
        resp_json = json.loads(resp)

        payload = decode_and_parse(resp_json["payload"])
        results = []

        self.__search_model.is_final_result_set = is_final
        if payload is not None:
            if payload is not None:
                results.append(payload)
            self.__search_model.contents = results

    def update_search_results(self):
        self.__client_service.get_updated_search_results()

    @property
    def remote_systems_model(self) -> RemoteSystemsModel:
        return self.__remote_systems_model

    @property
    def search_model(self) -> SystemSearchModel:
        return self.__search_model
