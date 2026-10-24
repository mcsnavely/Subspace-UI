import base64
import json
from unittest.mock import Mock

import pytest
from PyQt5 import QtCore

from controller.client_controller import ClientController
from utils.color_scheme import status_color
from view.custom_ui_components.remote_client.views.user_list_view import UserListView


@pytest.fixture
def user_list(qtbot, monkeypatch):
    session = Mock(id="session-1")
    monkeypatch.setattr(
        "view.custom_ui_components.remote_client.views.base_view.SessionFactory.instance",
        Mock(return_value=Mock(get_session=Mock(return_value=session))))
    service = Mock()
    controller = ClientController(service, False, Mock())
    view = UserListView(session.id, controller)
    qtbot.addWidget(view)
    return view, controller, service, session


def response(payload, code="OK", error=""):
    return json.dumps({
        "responseCode": code,
        "errorMessage": error,
        "payload": base64.b64encode(json.dumps(payload).encode()).decode(),
    }).encode()


def test_user_list_request_and_online_styling(user_list):
    view, controller, service, session = user_list
    view.refresh()
    service.request_all_users_with_status.assert_called_once_with(session.id)
    assert view.status_label.text() == "Loading users..."
    controller.received_users_with_status(session.id, response([
        {"username": "Online User", "status": "ONLINE",
         "lastConnectionDate": "2026-10-17T13:00:00Z", "lastIpAddress": "127.0.0.1:700"},
        {"username": "Offline User", "status": "OFFLINE",
         "lastConnectionDate": "2026-10-16T12:00:00Z", "lastIpAddress": "192.0.2.2"},
        {"username": "New User", "status": "OFFLINE",
         "lastConnectionDate": None, "lastIpAddress": None},
    ]))
    table = view.users_table
    assert table.rowCount() == 3
    assert [table.item(0, column).text() for column in range(3)] == [
        "Online User", "2026-10-17T13:00:00Z", "127.0.0.1:700"]
    assert table.item(0, 0).font().bold()
    assert table.item(0, 0).foreground().color() == status_color("attention")
    assert not table.item(1, 0).font().bold()
    assert table.item(1, 0).foreground().color() != status_color("attention")
    assert table.item(1, 1).text() == "2026-10-16T12:00:00Z"
    assert table.item(1, 2).text() == "192.0.2.2"
    assert table.item(2, 1).text() == "Never"
    assert table.item(2, 2).text() == "Unknown"
    assert view.status_label.text() == "3 users"

    controller.received_users_with_status(session.id, response([
        {"username": "Online User", "status": "OFFLINE"},
    ]))
    assert table.rowCount() == 1
    assert not table.item(0, 0).font().bold()
    assert table.item(0, 0).foreground().color() != status_color("attention")


def test_user_list_empty_and_session_isolation(user_list):
    view, controller, _, session = user_list
    view.refresh()
    controller.received_users_with_status("other-session", response([]))
    controller.received_users_with_status("other-session", response([], "DENIED"))
    assert view.status_label.text() == "Loading users..."
    controller.received_users_with_status(session.id, response([]))
    assert view.status_label.text() == "No users found"
    assert view.users_table.rowCount() == 0


@pytest.mark.parametrize("payload", [{}, [None], [{"username": "Invalid", "status": True}]])
def test_user_list_invalid_payload_reports_error(user_list, payload):
    view, controller, _, session = user_list
    controller.received_users_with_status(session.id, response(payload))
    assert "Invalid user status list" in view.status_label.text()


def test_user_list_server_and_transport_errors(user_list):
    view, controller, service, session = user_list
    controller.received_users_with_status(session.id, response([], "DENIED", "Access denied"))
    assert view.status_label.text() == "Unable to load users: Access denied"
    service.request_all_users_with_status.side_effect = OSError("Connection closed")
    view.refresh()
    assert view.status_label.text() == "Unable to load users: Connection closed"


def test_user_list_listener_registered_once_and_handles_response(user_list):
    view, controller, _, session = user_list
    controller.register_user_list_session(session)
    session.network.add_message_listener.assert_called_once()
    callback = session.network.add_message_listener.call_args.args[1]
    callback(response([]))
    assert view.status_label.text() == "No users found"
