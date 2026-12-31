# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json
from unittest.mock import Mock

from controller.notification_controller import NotificationController


def test_not_found_notification_response_clears_the_session_model(monkeypatch):
    session = Mock()
    session.notification_model.contents = [Mock()]
    session_factory = Mock()
    session_factory.get_session.return_value = session
    monkeypatch.setattr("controller.notification_controller.SessionFactory.instance", lambda: session_factory)
    controller = NotificationController(Mock(network=Mock()))

    controller.received_notif_response(json.dumps({
        "requestId": "session-1",
        "payload": "",
        "responseCode": "NOT_FOUND",
    }).encode("utf-8"))

    assert session.notification_model.contents == []


def test_remote_notification_event_refreshes_only_its_session_model(monkeypatch):
    session = Mock(id="session-1", network=Mock())
    session_factory = Mock()
    session_factory.get_session.return_value = session
    monkeypatch.setattr("controller.notification_controller.SessionFactory.instance", lambda: session_factory)
    controller = NotificationController(Mock(network=Mock()))
    controller.register_session(session)

    event = json.dumps({
        "eventType": "NOTIFICATIONS",
        "data": {"notifications": [{
            "id": 1,
            "unread": True,
            "message": "New message",
            "subject": "New notification",
            "fromUserId": "sender",
        }]},
    })
    event_response = json.dumps({
        "processingKey": "no_reply",
        "originator": "EventComponent",
        "targetAction": "send",
        "payload": base64.b64encode(event.encode("utf-8")).decode("utf-8"),
    }).encode("utf-8")
    matching_listeners = [
        call.args[1] for call in session.network.add_message_listener.call_args_list
        if call.args[0].matches(event_response)
    ]

    assert len(matching_listeners) == 1
    matching_listeners[0](event_response)

    notifications = session.notification_model.contents
    assert len(notifications) == 1
    assert notifications[0].id == 1
    assert notifications[0].unread
    assert notifications[0].subject == "New notification"
