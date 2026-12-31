# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PyQt6.QtCore import QSettings

from controller.main_controller import MainController
from model.network_status_model import NetworkStatusModel


@pytest.fixture
def compact(qtbot, tmp_path):
    session = SimpleNamespace(address="localhost", port=700, network=Mock(),
                              network_status_model=NetworkStatusModel())
    settings = QSettings(str(tmp_path / "maintenance.ini"), QSettings.Format.IniFormat)
    controller = MainController(session, 30, settings)
    session.network_status_model.connected = True
    completed = []
    controller.compact_completed.connect(lambda *args: completed.append(args))
    return controller, session, settings, completed


def reply(controller, session, payload=None, code="OK", request_id=None):
    request = json.loads(session.network.send_bytes.call_args_list[0].args[0])
    controller.compact_response.emit(json.dumps({
        "requestId": request_id or request["requestId"], "responseCode": code,
        "payload": base64.b64encode(json.dumps(payload).encode()).decode(),
    }).encode())


def test_success_persists_local_timestamp_and_refreshes_statistics(compact, qtbot):
    controller, session, settings, completed = compact
    assert controller.last_compact == ""
    controller.compact_database()
    request = json.loads(session.network.send_bytes.call_args.args[0])
    assert request["targetAction"] == "COMPACT_DATABASE"
    assert json.loads(base64.b64decode(request["payload"])) == {"chatRoomRetentionDays": 30}
    assert controller.compact_pending
    controller.compact_database()
    assert session.network.send_bytes.call_count == 1
    reply(controller, session, {"deletedChatRooms": 2})
    qtbot.waitUntil(lambda: bool(completed))
    assert completed == [(True, "Compact completed: 2 chat rooms removed.")]
    assert not controller.compact_pending
    assert controller.last_compact
    assert json.loads(session.network.send_bytes.call_args.args[0])["targetAction"] == "GET_SYSTEM_STATUS"
    reloaded = MainController(session, settings=QSettings(settings.fileName(), QSettings.Format.IniFormat))
    assert reloaded.last_compact == controller.last_compact
    other = SimpleNamespace(**{**vars(session), "port": 701})
    assert MainController(other, settings=settings).last_compact == ""


@pytest.mark.parametrize("payload,code", [
    ("denied", "NOT_AUTHORIZED"), ("database error", "INTERNAL_ERROR"),
    ({}, "OK"), ({"deletedChatRooms": -1}, "OK"),
    ({"deletedChatRooms": True}, "OK"), ({"deletedChatRooms": "1"}, "OK"),
    ([], "OK"), (None, "OK"),
])
def test_failures_preserve_last_success(compact, qtbot, payload, code):
    controller, session, settings, completed = compact
    settings.setValue("last_compact/localhost:700", "2026-01-01T00:00:00+00:00")
    controller.compact_database()
    reply(controller, session, payload, code)
    qtbot.waitUntil(lambda: bool(completed))
    assert completed[0][0] is False
    assert not controller.compact_pending
    assert controller.last_compact == "2026-01-01T00:00:00+00:00"
    assert session.network.send_bytes.call_count == 1


def test_unrelated_and_late_responses_do_not_set_timestamp(compact, qtbot):
    controller, session, _, completed = compact
    controller.compact_database()
    reply(controller, session, {"deletedChatRooms": 0}, request_id="other")
    qtbot.wait(10)
    assert completed == []
    assert controller.compact_pending
    controller.compact_timed_out()
    assert completed[0][0] is False
    reply(controller, session, {"deletedChatRooms": 0})
    qtbot.wait(10)
    assert len(completed) == 1
    assert controller.last_compact == ""


def test_disconnect_and_send_failure_are_explicit(compact):
    controller, session, _, completed = compact
    controller.compact_database()
    session.network_status_model.connected = False
    assert "Disconnected" in completed[-1][1]
    controller.compact_database()
    assert "Connect" in completed[-1][1]
    session.network_status_model.connected = True
    session.network.send_bytes.side_effect = OSError("test")
    controller.compact_database()
    assert "Unable to send" in completed[-1][1]
    assert controller.last_compact == ""


@pytest.mark.parametrize("text", ["invalid", "[]"])
def test_malformed_response_is_reported(compact, qtbot, text):
    controller, _, _, completed = compact
    controller.compact_database()
    controller.compact_response.emit(text)
    qtbot.waitUntil(lambda: bool(completed))
    assert completed[-1][0] is False
    assert "Invalid compact response" in completed[-1][1]
    assert controller.last_compact == ""


def test_local_timestamp_write_failure_is_reported(compact, qtbot):
    controller, session, _, completed = compact
    settings = Mock()
    settings.value.return_value = ""
    settings.status.return_value = QSettings.Status.AccessError
    controller._MainController__settings = settings
    controller.compact_database()
    reply(controller, session, {"deletedChatRooms": 0})
    qtbot.waitUntil(lambda: bool(completed))
    assert completed[-1][0] is False
    assert "could not be saved" in completed[-1][1]
    assert settings.setValue.call_args.args == ("last_compact/localhost:700", "")


@pytest.mark.parametrize("days", [0, -1, 36501, True, "30"])
def test_invalid_direct_retention_is_rejected(compact, days):
    _, session, settings, _ = compact
    with pytest.raises(ValueError):
        MainController(session, days, settings)
