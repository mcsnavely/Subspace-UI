# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json
from unittest.mock import Mock

from controller.services.chat_service import ChatService


def test_chat_action_is_sent_to_chat_component_with_json_payload(monkeypatch):
    session = Mock()
    monkeypatch.setattr(
        "controller.services.chat_service.SessionFactory.instance",
        lambda: Mock(get_session=Mock(return_value=session)))
    service = ChatService()
    payload = {"roomKey": "lobby", "fromUserId": 42, "inviteeUserIds": [51]}

    service.send_action("session-1", "request-1", "START_ROOM", payload)

    sent_message = json.loads(session.network.send_bytes.call_args.args[0])
    assert sent_message["requestId"] == "request-1"
    assert sent_message["targetKey"] == "ChatComponent"
    assert sent_message["targetAction"] == "START_ROOM"
    assert json.loads(base64.b64decode(sent_message["payload"])) == payload
