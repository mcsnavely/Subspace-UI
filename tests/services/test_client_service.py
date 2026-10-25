import base64
import json
from unittest.mock import Mock

import pytest

from controller.services.client_service import ClientService


def test_get_all_users_with_status_uses_selected_session(monkeypatch):
    local_network = Mock()
    remote_network = Mock()
    factory = Mock(get_session=Mock(return_value=Mock(network=remote_network)))
    monkeypatch.setattr("controller.services.client_service.SessionFactory.instance",
                        Mock(return_value=factory))
    ClientService(local_network).request_all_users_with_status("remote-session")
    factory.get_session.assert_called_once_with("remote-session")
    local_network.send_bytes.assert_not_called()
    message = json.loads(remote_network.send_bytes.call_args.args[0])
    assert message["requestId"] == "remote-session"
    assert message["targetKey"] == "AdminComponent"
    assert message["targetAction"] == "GET_ALL_USERS_WITH_STATUS"
    assert message["payload"] == ""


def test_get_all_users_with_status_rejects_inactive_session(monkeypatch):
    monkeypatch.setattr("controller.services.client_service.SessionFactory.instance",
                        Mock(return_value=Mock(get_session=Mock(return_value=None))))
    with pytest.raises(RuntimeError, match="inactive session"):
        ClientService(Mock()).request_all_users_with_status("missing")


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
