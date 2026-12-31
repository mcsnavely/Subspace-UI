# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import json

from controller.services.messaging.MessageCreator import MessageCreator
from controller.services.session.session_factory import SessionFactory


class ChatService:
    def send_action(self, session_id: str, request_id: str, action: str, payload: dict) -> None:
        session = SessionFactory.instance().get_session(session_id)
        if session is None:
            raise RuntimeError("Cannot send chat request for an inactive session")

        message = MessageCreator.create_socket_message(
            request_id, "ChatComponent", action, json.dumps(payload, separators=(",", ":")))
        session.network.send_bytes(message)

