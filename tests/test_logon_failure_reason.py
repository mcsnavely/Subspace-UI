# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json

import pytest

from controller.services.session.remote_session import RemoteSession
from utils.utilities import decode_error_text
from utils.version import UI_VERSION


@pytest.mark.parametrize("payload, expected", [
    (base64.b64encode(b"User is banned").decode("ascii"), "User is banned"),
    ("Plain text error", "Plain text error"),
    ("", ""),
    (None, None),
    # Valid base64 that decodes to binary is not readable text, so the raw value is kept.
    (base64.b64encode(b"\x00\xff\x10").decode("ascii"), base64.b64encode(b"\x00\xff\x10").decode("ascii")),
])
def test_decode_error_text(payload, expected):
    assert decode_error_text(payload) == expected


@pytest.mark.parametrize("response, reason", [
    ({"responseCode": "BAD_REQUEST", "payload": base64.b64encode(b"User is banned").decode("ascii")},
     "User is banned"),
    ({"responseCode": "BAD_REQUEST", "payload": "User is banned"}, "User is banned"),
    ({"responseCode": "NOT_AUTHORIZED", "errorMessage": "Bad password", "payload": "ignored"}, "Bad password"),
])
def test_rejected_logon_reports_server_reason(qtbot, response, reason):
    session = RemoteSession("127.0.0.1", 1, "7", "Live.7", "secret", False, None)
    failures = []
    session.remote_system_connection_failed.connect(failures.append)

    session.received_logon_response(json.dumps(response))

    assert failures == ["Unable to connect to 127.0.0.1:1 -- response code is {0}\n{1}".format(
        response["responseCode"], reason)]
    assert not session.network_status_model.connected


def test_guest_connection_uses_guest_services_without_requesting_them(qtbot, monkeypatch):
    session = RemoteSession("127.0.0.1", 1, "", "", "", False, None)
    network = session._RemoteSession__network
    sent = []
    monkeypatch.setattr(network, "connect", lambda address, port: None)
    monkeypatch.setattr(network, "send_bytes", sent.append)
    monkeypatch.setattr(session, "delayed_connection_emit", lambda: None)

    session.connect()
    assert [json.loads(message)["targetAction"] for message in sent] == ["GET_SERVER_VERSION"]
    assert not session.network_status_model.connected

    version_payload = base64.b64encode(json.dumps({"version": UI_VERSION}).encode("utf-8")).decode("ascii")
    with qtbot.waitSignal(session.available_services_model.available_services_model_changed):
        session.received_server_version_response(json.dumps({"responseCode": "OK", "payload": version_payload}))

    assert session.network_status_model.connected
    assert len(sent) == 1
    assert {(service["componentName"], service["targetAction"])
            for service in session.available_services_model.contents["availableServices"]} == {
        ("WelcomeComponent", "GET_ALL_WELCOME_ENTRIES"),
        ("AdminComponent", "REQUEST_REGISTRATION_FORM"),
        ("AdminComponent", "PROCESS_REGISTRATION_FORM"),
    }
