# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json

import pytest

import controller.services.session.remote_session as remote_session_module
from controller.services.session.remote_session import RemoteSession
from utils.version import UI_VERSION, Version, is_compatible, parse_version


def version_response(version, response_code="OK"):
    payload = base64.b64encode(json.dumps({"version": version}).encode("utf-8")).decode("ascii")
    return json.dumps({"responseCode": response_code, "payload": payload})


@pytest.mark.parametrize("text, expected", [
    ("0.40.0", Version(0, 40, 0)),
    ("0.40.1-SNAPSHOT", Version(0, 40, 1)),
    (" 12.3.45+build.7 ", Version(12, 3, 45)),
])
def test_parse_version(text, expected):
    assert parse_version(text) == expected
    assert str(parse_version(text)) == "{0}.{1}.{2}".format(*expected)


@pytest.mark.parametrize("text", ["", "1.2", "1.2.3.4", "a.b.c", "v1.2.3", None, 123])
def test_parse_version_rejects_malformed_values(text):
    with pytest.raises(ValueError):
        parse_version(text)


@pytest.mark.parametrize("ui, server, compatible", [
    ("0.40.0", "0.40.9-SNAPSHOT", True),
    ("0.40.0", "0.41.0", False),
    ("1.40.0", "0.40.0", False),
])
def test_is_compatible_compares_major_and_minor_only(ui, server, compatible):
    assert is_compatible(parse_version(ui), parse_version(server)) is compatible


@pytest.fixture()
def session(monkeypatch):
    session = RemoteSession("127.0.0.1", 1, "7", "Live.7", "secret", False, None)
    network = session._RemoteSession__network
    session.sent = []
    session.logins = []
    monkeypatch.setattr(network, "connect", lambda address, port: None)
    monkeypatch.setattr(network, "send_bytes", session.sent.append)
    monkeypatch.setattr(network, "login", lambda *args, **kwargs: session.logins.append(kwargs))
    return session


def test_connect_requests_version_before_logon(qtbot, session):
    session.connect()

    request = json.loads(session.sent[0])
    assert (request["targetKey"], request["targetAction"]) == ("AdminComponent", "GET_SERVER_VERSION")
    assert session.logins == []
    assert session.server_version is None


def test_compatible_server_logs_on_and_remembers_version(qtbot, session):
    server_version = "{0}.{1}.99-SNAPSHOT".format(*parse_version(UI_VERSION)[:2])
    failures = []
    session.remote_system_connection_failed.connect(failures.append)
    session.connect()

    session.received_server_version_response(version_response(server_version))

    assert failures == []
    assert session.server_version == server_version
    assert session.logins == [{"user_id": "7", "user_name": "Live.7", "password": "secret"}]

    session.disconnect()
    assert session.server_version is None


@pytest.mark.parametrize("response, detail", [
    (version_response("999.0.0"), "the server is version 999.0.0 but this UI is version " + UI_VERSION),
    (json.dumps({"responseCode": "NOT_AUTHORIZED", "errorMessage": "Not authorized"}),
     "the server did not report its version (Not authorized)"),
    (json.dumps({"responseCode": "BAD_REQUEST"}), "the server did not report its version (BAD_REQUEST)"),
    (version_response("not-a-version"), "the server version response could not be read"),
    ("not json", "the server version response could not be read"),
    (json.dumps({"responseCode": "OK", "payload": base64.b64encode(b"{}").decode("ascii")}),
     "the server version response could not be read"),
])
def test_incompatible_or_unreadable_version_fails_connection(qtbot, session, response, detail):
    failures = []
    incompatible = []
    session.remote_system_connection_failed.connect(failures.append)
    session.server_version_incompatible.connect(incompatible.append)
    session.connect()

    session.received_server_version_response(response)

    assert len(failures) == 1
    assert failures == incompatible
    assert failures[0].startswith("Incompatible server version at 127.0.0.1:1: ")
    assert detail in failures[0]
    assert session.logins == []
    assert session.server_version is None
    assert not session.network_status_model.connected


def test_mismatch_message_names_both_major_minor_pairs(qtbot, session, monkeypatch):
    monkeypatch.setattr(remote_session_module, "UI_VERSION", "1.2.3")
    failures = []
    session.remote_system_connection_failed.connect(failures.append)

    session.received_server_version_response(version_response("1.3.0"))

    assert "(1.3 vs 1.2)" in failures[0]


def test_logon_send_failure_is_reported(qtbot, session, monkeypatch):
    def broken_login(*args, **kwargs):
        raise OSError("socket closed")

    monkeypatch.setattr(session._RemoteSession__network, "login", broken_login)
    failures = []
    session.remote_system_connection_failed.connect(failures.append)

    session.received_server_version_response(version_response(UI_VERSION))

    assert failures == ["Unable to connect to 127.0.0.1:1 -- socket closed"]


def test_guest_with_incompatible_server_is_not_connected(qtbot, monkeypatch):
    guest = RemoteSession("127.0.0.1", 1, "", "", "", False, None)
    monkeypatch.setattr(guest._RemoteSession__network, "connect", lambda address, port: None)
    monkeypatch.setattr(guest._RemoteSession__network, "send_bytes", lambda message: None)
    failures = []
    guest.remote_system_connection_failed.connect(failures.append)
    guest.connect()

    guest.received_server_version_response(version_response("999.0.0"))

    assert len(failures) == 1 and "Incompatible server version" in failures[0]
    assert not guest.network_status_model.connected
    assert not guest.available_services_model.contents
