# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import hmac
import json
from unittest.mock import Mock

import pytest

from controller.data_transfer_objects.remote_system_dto import SystemBuilder
from controller.services.client_service import ClientService


def decode_message_payload(network):
    message = json.loads(network.send_bytes.call_args.args[0])
    return message, json.loads(base64.b64decode(message["payload"]))


def test_get_all_users_with_status_uses_selected_session(monkeypatch):
    local_network = Mock()
    remote_network = Mock()
    factory = Mock(get_session=Mock(return_value=Mock(network=remote_network)))
    monkeypatch.setattr("controller.services.client_service.SessionFactory.instance",
                        Mock(return_value=factory))
    ClientService(local_network).request_all_users_with_status("remote-session", "request-1")
    factory.get_session.assert_called_once_with("remote-session")
    local_network.send_bytes.assert_not_called()
    message = json.loads(remote_network.send_bytes.call_args.args[0])
    assert message["requestId"] == "request-1"
    assert message["targetKey"] == "AdminComponent"
    assert message["targetAction"] == "GET_ALL_USERS_WITH_STATUS"
    assert message["payload"] == ""


def test_get_all_users_with_status_rejects_inactive_session(monkeypatch):
    monkeypatch.setattr("controller.services.client_service.SessionFactory.instance",
                        Mock(return_value=Mock(get_session=Mock(return_value=None))))
    with pytest.raises(RuntimeError, match="inactive session"):
        ClientService(Mock()).request_all_users_with_status("missing", "request-1")


def test_disconnect_users_sends_ids_and_ban_flag(monkeypatch):
    remote_network = Mock()
    factory = Mock(get_session=Mock(return_value=Mock(network=remote_network)))
    monkeypatch.setattr("controller.services.client_service.SessionFactory.instance",
                        Mock(return_value=factory))
    ClientService(Mock()).request_disconnect_users("remote-session", [7, "8"], True)
    message = json.loads(remote_network.send_bytes.call_args.args[0])
    assert message["targetKey"] == "AdminComponent"
    assert message["targetAction"] == "DISCONNECT_USERS"
    assert json.loads(base64.b64decode(message["payload"])) == {"userIds": [7, 8], "ban": True}


def test_disconnect_users_rejects_inactive_session(monkeypatch):
    monkeypatch.setattr("controller.services.client_service.SessionFactory.instance",
                        Mock(return_value=Mock(get_session=Mock(return_value=None))))
    with pytest.raises(RuntimeError, match="inactive session"):
        ClientService(Mock()).request_disconnect_users("missing", [1], False)


def test_add_remote_system_json_encodes_user_values():
    values = {
        "systemName": 'Remote "Station" \\ archive',
        "ipAddress": 'host:"quoted"',
        "userId": 'user"\\id',
        "userName": 'name "quoted" \\ value',
        "password": 'pass"\\word',
    }
    system = (SystemBuilder().with_name(values["systemName"]).with_ip_address(values["ipAddress"])
              .with_user_id(values["userId"]).with_user_name(values["userName"])
              .with_password(values["password"]).build())
    network = Mock()

    ClientService(network).add_new_remote_system(system)

    message, payload = decode_message_payload(network)
    assert message["targetAction"] == "ADD_ENTRY"
    assert {key: value for key, value in payload.items() if key != "password"} == {
        key: value for key, value in values.items() if key != "password"
    }
    assert hmac.compare_digest(payload["password"], values["password"])


def test_update_remote_system_json_encodes_user_values():
    values = {
        "remoteLoginId": 42,
        "addressBookId": 24,
        "systemName": 'Remote "Station" \\ archive',
        "ipAddress": 'host:"quoted"',
        "userId": 'user"\\id',
        "userName": 'name "quoted" \\ value',
        "password": 'pass"\\word',
    }
    system = (SystemBuilder().with_remote_login_id(values["remoteLoginId"])
              .with_id(values["addressBookId"]).with_name(values["systemName"])
              .with_ip_address(values["ipAddress"]).with_user_id(values["userId"])
              .with_user_name(values["userName"]).with_password(values["password"]).build())
    network = Mock()

    ClientService(network).update_remote_system(system)

    message, payload = decode_message_payload(network)
    assert message["targetAction"] == "UPDATE_ENTRY"
    assert {key: value for key, value in payload.items() if key != "password"} == {
        key: value for key, value in values.items() if key != "password"
    }
    assert hmac.compare_digest(payload["password"], values["password"])


def test_update_remote_system_without_login_sends_null_login_id():
    system = (SystemBuilder().with_remote_login_id("None").with_id(24).with_name("Station")
              .with_ip_address("localhost").build())
    network = Mock()

    ClientService(network).update_remote_system(system)

    _, payload = decode_message_payload(network)
    assert payload["remoteLoginId"] is None
