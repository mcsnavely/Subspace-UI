# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import json

from controller.services.base_service import BaseService
from controller.services.messaging.MessageCreator import MessageCreator
from controller.services.session.session_factory import SessionFactory


class ClientService(BaseService):
    def __init__(self, network):
        super().__init__(network)

    def request_all_users_with_status(self, session_id: str, request_id: str) -> None:
        session = SessionFactory.instance().get_session(session_id)
        if session is None:
            raise RuntimeError("Cannot list users for an inactive session")
        message = MessageCreator.create_socket_message(
            request_id, "AdminComponent", "GET_ALL_USERS_WITH_STATUS", "")
        session.network.send_bytes(message)

    def request_disconnect_users(self, session_id: str, user_ids, ban: bool) -> None:
        session = SessionFactory.instance().get_session(session_id)
        if session is None:
            raise RuntimeError("Cannot disconnect users for an inactive session")
        payload = json.dumps({"userIds": [int(user_id) for user_id in user_ids], "ban": bool(ban)})
        message = MessageCreator.create_socket_message(
            session_id, "AdminComponent", "DISCONNECT_USERS", payload)
        session.network.send_bytes(message)

    def request_set_user_avatar(self, session_id: str, avatar: str) -> None:
        session = SessionFactory.instance().get_session(session_id)
        if session is None:
            raise RuntimeError("Cannot update the avatar for an inactive session")
        message = MessageCreator.create_socket_message(
            session_id, "AdminComponent", "SET_USER_AVATAR", json.dumps({"avatar": avatar or ""}))
        session.network.send_bytes(message)

    def request_user_avatars(self, session_id: str, user_ids=None) -> None:
        session = SessionFactory.instance().get_session(session_id)
        if session is None:
            raise RuntimeError("Cannot load avatars for an inactive session")
        payload = json.dumps({"userIds": [int(user_id) for user_id in user_ids or []]})
        message = MessageCreator.create_socket_message(
            session_id, "AdminComponent", "GET_USER_AVATARS", payload)
        session.network.send_bytes(message)

    def request_all_remote_systems(self) -> None:
        get_systems_message = \
            MessageCreator.create_socket_message("get_all_systems", "AddressBookComponent",
                                                 "GET_ALL_ENTRIES", "")
        self._local_network.send_bytes(get_systems_message)

    def add_new_remote_system(self, new_remote_system) -> None:
        payload = json.dumps({
            "systemName": new_remote_system.systemName,
            "ipAddress": new_remote_system.ipAddress,
            "userId": new_remote_system.userId,
            "userName": new_remote_system.userName,
            "password": new_remote_system.password,
        })

        add_system_message = MessageCreator.create_socket_message(
            "add_system", "AddressBookComponent", "ADD_ENTRY", payload)
        self._local_network.send_bytes(add_system_message)

    def delete_remote_system(self, _id) -> None:
        payload = '{"addressBookId":' + str(_id) + '}'

        delete_system_message = MessageCreator.create_socket_message(
            "delete_system", "AddressBookComponent", "REMOVE_ENTRY", payload)
        self._local_network.send_bytes(delete_system_message)

    def update_remote_system(self, updated_remote_system) -> None:
        payload = json.dumps({
            "remoteLoginId": None if updated_remote_system.remoteLoginId in (None, "", "None")
            else int(updated_remote_system.remoteLoginId),
            "addressBookId": int(updated_remote_system.addressBookId),
            "systemName": updated_remote_system.systemName,
            "ipAddress": updated_remote_system.ipAddress,
            "userId": updated_remote_system.userId,
            "userName": updated_remote_system.userName,
            "password": updated_remote_system.password,
        })

        update_system_message = MessageCreator.create_socket_message(
            "update_system", "AddressBookComponent", "UPDATE_ENTRY", payload)
        self._local_network.send_bytes(update_system_message)

    def send_search_request(self, search_for, origin_system_name) -> None:
        # The origin name is included for servers that rely on the client-supplied request identity.
        payload = json.dumps({
            "originIpAddress": "192.168.0.0.1",
            "originSystemName": origin_system_name,
            "currentDepth": 0,
            "maxDepth": 6,
            "searchTerms": [search_for],
        })

        search_message = MessageCreator.create_socket_message(
            "system_search", "SixDegreesComponent", "FIND_USER", payload)
        self._local_network.send_bytes(search_message)

    def get_updated_search_results(self) -> None:
        search_message = MessageCreator.create_socket_message_extended("",
                                                                       "system_search", "SixDegreesComponent",
                                                                       "FIND_USER_RESPONSE", "")
        self._local_network.send_bytes(search_message)
