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

from controller.client_controller import ClientController
from controller.services.client_service import ClientService
from controller.services.session.session_factory import SessionFactory


def encode(value):
    return base64.b64encode(json.dumps(value).encode()).decode()


def response(code="OK", payload=""):
    return json.dumps({"responseCode": code, "payload": payload})


@pytest.fixture
def session(monkeypatch):
    session = Mock()
    session.id = "session-1"
    session.user_id = "9"
    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _: session)
    return session


@pytest.fixture
def controller(session):
    service = Mock()
    return ClientController(service, False, Mock())


def test_requests_register_listeners_once_and_reach_the_service(controller, session):
    controller.request_user_avatars("session-1", [1, 2])
    controller.set_user_avatar("session-1", "abc")
    assert session.network.add_message_listener.call_count == 2
    client_service = controller._ClientController__client_service
    client_service.request_user_avatars.assert_called_once_with("session-1", [1, 2])
    client_service.request_set_user_avatar.assert_called_once_with("session-1", "abc")


def test_requests_need_an_active_session(controller, monkeypatch):
    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _: None)
    with pytest.raises(RuntimeError):
        controller.request_user_avatars("gone")
    with pytest.raises(RuntimeError):
        controller.set_user_avatar("gone", "abc")


def test_received_avatars_update_the_model(controller):
    controller.received_user_avatars("session-1", response(payload=encode(
        [{"userId": 1, "avatar": "aaa"}, {"userId": 2, "avatar": None}])))
    assert controller.avatars_model.get("session-1", 1) == "aaa"
    assert controller.avatars_model.get("session-1", 2) is None


def test_requested_users_missing_from_the_reply_are_cleared(controller, session):
    controller.received_user_avatars("session-1", response(payload=encode(
        [{"userId": 1, "avatar": "aaa"}, {"userId": 2, "avatar": "bbb"}])))
    controller.request_user_avatars("session-1", [1])
    controller.received_user_avatars("session-1", response(payload=encode([])))
    assert controller.avatars_model.get("session-1", 1) is None
    assert controller.avatars_model.get("session-1", 2) == "bbb"


def test_full_list_reply_clears_users_that_lost_their_avatar(controller, session):
    controller.received_user_avatars("session-1", response(payload=encode(
        [{"userId": 1, "avatar": "aaa"}, {"userId": 2, "avatar": "bbb"}])))
    controller.request_user_avatars("session-1")
    controller.received_user_avatars("session-1", response(payload=encode([{"userId": 2, "avatar": "bbb"}])))
    assert controller.avatars_model.get("session-1", 1) is None
    assert controller.avatars_model.get("session-1", 2) == "bbb"


@pytest.mark.parametrize("raw", [
    "not json", response("INTERNAL_ERROR"), response(payload=encode({"a": 1})),
    response(payload=encode([{"avatar": "x"}])), response(payload="%%%")])
def test_bad_avatar_lists_are_ignored(controller, raw):
    controller.received_user_avatars("session-1", raw)
    assert controller.avatars_model.get("session-1", 1) is None


def test_successful_update_stores_the_pending_avatar(controller, session):
    controller.set_user_avatar("session-1", "pic")
    spy = QSignalSpy(controller.avatar_update_succeeded)
    controller.received_set_avatar("session-1", response())
    assert controller.avatars_model.get("session-1", 9) == "pic"
    assert [call[0] for call in spy] == ["session-1"]


def test_removing_an_avatar_clears_it(controller, session):
    controller.set_user_avatar("session-1", "pic")
    controller.received_set_avatar("session-1", response())
    controller.set_user_avatar("session-1", "")
    controller.received_set_avatar("session-1", response())
    assert controller.avatars_model.get("session-1", 9) is None


def test_successful_update_without_a_user_id_keeps_the_model_empty(controller, session):
    session.user_id = None
    controller.set_user_avatar("session-1", "pic")
    controller.received_set_avatar("session-1", response())
    assert controller.avatars_model.get("session-1", 9) is None


@pytest.mark.parametrize("raw,expected", [
    (response("BAD_REQUEST", base64.b64encode(b"Avatar is too large").decode()), "Avatar is too large"),
    (response("BAD_REQUEST"), "BAD_REQUEST"),
    ("not json", "Unable to read avatar response")])
def test_failed_update_is_reported_and_not_stored(controller, session, raw, expected):
    controller.set_user_avatar("session-1", "pic")
    spy = QSignalSpy(controller.avatar_update_failed)
    controller.received_set_avatar("session-1", raw)
    assert len(spy) == 1 and expected in spy[0][1]
    assert controller.avatars_model.get("session-1", 9) is None


def test_listeners_route_server_responses(controller, session):
    controller.request_user_avatars("session-1")
    listeners = [call.args[1] for call in session.network.add_message_listener.call_args_list]
    listeners[0](response(payload=encode([{"userId": 3, "avatar": "zzz"}])))
    assert controller.avatars_model.get("session-1", 3) == "zzz"
    controller.set_user_avatar("session-1", "mine")
    listeners[1](response())
    assert controller.avatars_model.get("session-1", 9) == "mine"


def test_service_sends_avatar_messages(session, monkeypatch):
    sent = []
    session.network.send_bytes.side_effect = sent.append
    monkeypatch.setattr("controller.services.client_service.MessageCreator.create_socket_message",
                        lambda *args: args)
    service = ClientService(Mock())
    service.request_set_user_avatar("session-1", "abc")
    service.request_set_user_avatar("session-1", "")
    service.request_user_avatars("session-1", ["4"])
    service.request_user_avatars("session-1")
    assert sent == [
        ("session-1", "AdminComponent", "SET_USER_AVATAR", json.dumps({"avatar": "abc"})),
        ("session-1", "AdminComponent", "SET_USER_AVATAR", json.dumps({"avatar": ""})),
        ("session-1", "AdminComponent", "GET_USER_AVATARS", json.dumps({"userIds": [4]})),
        ("session-1", "AdminComponent", "GET_USER_AVATARS", json.dumps({"userIds": []})),
    ]


def test_service_requires_an_active_session(monkeypatch):
    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _: None)
    service = ClientService(Mock())
    with pytest.raises(RuntimeError):
        service.request_set_user_avatar("gone", "abc")
    with pytest.raises(RuntimeError):
        service.request_user_avatars("gone")
