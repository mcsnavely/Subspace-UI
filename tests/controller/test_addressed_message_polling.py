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
from model.network_status_model import NetworkStatusModel
from model.notification_model import NotificationModel


@pytest.fixture
def polling(qtbot, monkeypatch):
    session = Mock()
    session.id = "session-1"
    session.user_id = "2"
    session.network_status_model = NetworkStatusModel()
    session.network_status_model.connected = True
    session.messages_model = MessagesModel()
    session.notification_model = NotificationModel()
    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _: session)
    service = Mock()
    controller = MessagingController(service)
    controller.register_session(session)
    yield controller, service, session
    controller.stop_polling()


def complete(qtbot, controller, service, session, ids, code="OK"):
    controller.poll_addressed_messages(session.id)
    controller.read_response_received.emit({
        "requestId": service.get_unread_addressed_message_ids.call_args.args[1],
        "responseCode": code, "payload": base64.b64encode(json.dumps(ids).encode()).decode()})
    qtbot.wait(1)


def test_default_timer_is_five_minutes_and_not_an_immediate_poll(polling):
    controller, service, session = polling
    timer = controller._MessagingController__poll_timers[session.id]
    assert timer.interval() == 300000
    assert timer.isActive()
    service.get_unread_addressed_message_ids.assert_not_called()


def test_alerts_only_when_unread_count_increases_and_dismissal_does_not_repeat(qtbot, polling):
    controller, service, session = polling
    alerts = QSignalSpy(session.notification_model.new_notifications_received)
    for ids, expected_alerts in [
            ([], 0), ([1, 2], 1), ([1, 2], 1), ([2], 1), ([2, 3], 2),
            ([4, 5], 2), ([], 2), ([6], 3)]:
        complete(qtbot, controller, service, session, ids)
        assert len(alerts) == expected_alerts
    session.notification_model.dismiss_temporary_alert()
    complete(qtbot, controller, service, session, [6])
    assert len(alerts) == 3
    assert session.notification_model.temporary_alert is None


def test_offline_session_stops_timer_and_does_not_poll_or_show_late_alert(qtbot, polling):
    controller, service, session = polling
    controller.poll_addressed_messages(session.id)
    pending_id = service.get_unread_addressed_message_ids.call_args.args[1]
    session.network_status_model.connected = False
    qtbot.wait(1)
    assert not controller._MessagingController__poll_timers[session.id].isActive()
    controller.poll_addressed_messages(session.id)
    assert service.get_unread_addressed_message_ids.call_count == 1
    controller.read_response_received.emit({
        "requestId": pending_id, "responseCode": "OK",
        "payload": base64.b64encode(b"[101]").decode()})
    qtbot.wait(1)
    assert session.notification_model.temporary_alert is None
    session.network_status_model.connected = True
    qtbot.wait(1)
    assert controller._MessagingController__poll_timers[session.id].isActive()


def test_inflight_polls_are_not_duplicated(qtbot, polling):
    controller, service, session = polling
    controller.poll_addressed_messages(session.id)
    controller.poll_addressed_messages(session.id)
    service.get_unread_addressed_message_ids.assert_called_once()


@pytest.mark.parametrize("payload,code", [({}, "OK"), ([True], "OK"), ([1, 1], "OK"),
                                         ([], "NOT_AUTHORIZED")])
def test_poll_errors_are_reported_and_do_not_generate_alerts(qtbot, polling, payload, code):
    controller, service, session = polling
    errors = QSignalSpy(controller.read_tracking_error)
    complete(qtbot, controller, service, session, payload, code)
    assert len(errors) == 1
    assert session.notification_model.temporary_alert is None


def push_board_change(qtbot, session, payload):
    listener = session.network.add_message_listener.call_args_list[-1].args[1]
    encoded = base64.b64encode(json.dumps(payload).encode()).decode()
    listener(json.dumps({"payload": encoded}).encode())
    qtbot.wait(1)


def test_pushed_topic_change_refreshes_topics(qtbot, polling):
    controller, service, session = polling
    service.get_all_message_topics.reset_mock()
    push_board_change(qtbot, session, {"changeType": "TOPICS"})
    service.get_all_message_topics.assert_called_once_with(session.id)
    service.get_messages_by_topic.assert_not_called()


def test_pushed_message_change_for_open_topic_refreshes_messages_and_addressed_alert(qtbot, polling):
    controller, service, session = polling
    controller.get_messages_by_topic(session.id, "25")
    service.get_messages_by_topic.reset_mock()
    service.get_all_message_topics.reset_mock()
    push_board_change(qtbot, session, {"changeType": "MESSAGES", "topicId": 25})
    service.get_messages_by_topic.assert_called_once_with(session.id, "25")
    service.get_unread_addressed_message_ids.assert_called_once()
    service.get_all_message_topics.assert_not_called()


def test_pushed_message_change_for_other_topic_refreshes_topics_and_unread(qtbot, polling):
    controller, service, session = polling
    controller.get_messages_by_topic(session.id, "25")
    service.get_messages_by_topic.reset_mock()
    service.get_all_message_topics.reset_mock()
    service.get_unread_message_ids.reset_mock()
    controller._MessagingController__read_requests.clear()
    push_board_change(qtbot, session, {"changeType": "MESSAGES", "topicId": 26})
    service.get_messages_by_topic.assert_not_called()
    service.get_all_message_topics.assert_called_once_with(session.id)
    service.get_unread_message_ids.assert_called_once()


@pytest.mark.parametrize("payload", [[], {"changeType": "OTHER"}, {"changeType": "MESSAGES"},
                                     {"changeType": "MESSAGES", "topicId": True},
                                     {"changeType": "MESSAGES", "topicId": 0}])
def test_invalid_board_change_push_is_ignored(qtbot, polling, payload):
    controller, service, session = polling
    service.get_all_message_topics.reset_mock()
    push_board_change(qtbot, session, payload)
    service.get_all_message_topics.assert_not_called()
    service.get_messages_by_topic.assert_not_called()
    service.get_unread_addressed_message_ids.assert_not_called()
