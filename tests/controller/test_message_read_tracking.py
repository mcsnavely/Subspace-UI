# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json
from unittest.mock import Mock

import pytest
from PyQt6.QtTest import QSignalSpy

from controller.messaging_controller import MessagingController
from controller.services.session.session_factory import SessionFactory
from model.messages_model import MessagesModel


def payload(value):
    return base64.b64encode(json.dumps(value).encode()).decode()


@pytest.fixture
def reader(qtbot, monkeypatch):
    session = Mock()
    session.id = "session-1"
    session.messages_model = MessagesModel()
    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _: session)
    service = Mock()
    controller = MessagingController(service)
    controller.register_session(session)
    return controller, service, session


def reply(qtbot, controller, request_id, action, value=None, code="OK"):
    controller.read_response_received.emit({
        "requestId": request_id, "targetAction": action, "responseCode": code,
        "payload": payload(value)})
    qtbot.wait(1)


def test_confirmed_read_updates_only_its_user_and_stale_snapshots_are_refetched(qtbot, reader):
    controller, service, session = reader
    snapshot_id = service.get_unread_message_ids.call_args.args[1]
    reply(qtbot, controller, snapshot_id, "GET_UNREAD_MESSAGE_IDS", {"42": [101, 102]})
    assert session.messages_model.unread_by_topic == {"42": [101, 102]}
    controller.mark_message_read(session.id, "101")
    controller.mark_message_read(session.id, "101")
    service.mark_message_read.assert_called_once()
    mark_id = service.mark_message_read.call_args.args[1]
    controller.get_unread_message_ids(session.id)
    stale_id = service.get_unread_message_ids.call_args.args[1]
    reply(qtbot, controller, mark_id, "MARK_MESSAGE_READ")
    assert session.messages_model.unread_by_topic == {"42": [102]}
    reply(qtbot, controller, stale_id, "GET_UNREAD_MESSAGE_IDS", {"42": [101, 102]})
    assert session.messages_model.unread_by_topic == {"42": [102]}
    latest_id = service.get_unread_message_ids.call_args.args[1]
    assert latest_id != stale_id
    reply(qtbot, controller, latest_id, "GET_UNREAD_MESSAGE_IDS", {"42": [102]})


@pytest.mark.parametrize("failure", ["NOT_AUTHORIZED", "BAD_REQUEST"])
def test_failed_mark_does_not_clear_unread_state(qtbot, reader, failure):
    controller, service, session = reader
    session.messages_model.unread_by_topic = {"42": [101]}
    errors = QSignalSpy(controller.read_tracking_error)
    controller.mark_message_read(session.id, "101")
    reply(qtbot, controller, service.mark_message_read.call_args.args[1],
          "MARK_MESSAGE_READ", code=failure)
    assert session.messages_model.unread_by_topic == {"42": [101]}
    assert len(errors) == 1
    assert failure in errors[0][1]


@pytest.mark.parametrize("invalid", [[], {"42": "101"}, {"42": [True]}, {"not-a-topic": [101]}])
def test_invalid_snapshot_is_reported_not_treated_as_all_read(qtbot, reader, invalid):
    controller, service, session = reader
    errors = QSignalSpy(controller.read_tracking_error)
    reply(qtbot, controller, service.get_unread_message_ids.call_args.args[1],
          "GET_UNREAD_MESSAGE_IDS", invalid)
    assert session.messages_model.unread_by_topic is None
    assert len(errors) == 1


def test_read_timeout_remains_unread_and_allows_retry(qtbot, reader):
    controller, service, session = reader
    session.messages_model.unread_by_topic = {"42": [101]}
    errors = QSignalSpy(controller.read_tracking_error)
    controller.mark_message_read(session.id, "101")
    request_id = service.mark_message_read.call_args.args[1]
    controller._MessagingController__read_timed_out(request_id)
    assert session.messages_model.unread_by_topic == {"42": [101]}
    assert "Timed out" in errors[0][1]
    controller.mark_message_read(session.id, "101")
    assert service.mark_message_read.call_count == 2


def test_disconnection_cancels_pending_acknowledgments(qtbot, reader):
    controller, service, session = reader
    session.messages_model.unread_by_topic = {"42": [101]}
    controller.mark_message_read(session.id, "101")
    request_id = service.mark_message_read.call_args.args[1]
    controller.read_session_disconnected.emit(session.id)
    qtbot.wait(1)
    reply(qtbot, controller, request_id, "MARK_MESSAGE_READ")
    assert session.messages_model.unread_by_topic == {"42": [101]}
