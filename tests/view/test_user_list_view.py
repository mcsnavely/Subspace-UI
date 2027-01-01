# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json
from unittest.mock import Mock, ANY

import pytest
from PyQt6 import QtCore, QtWidgets

from controller.client_controller import ClientController
from utils.color_scheme import status_color
from view.custom_ui_components.remote_client.views.user_list_view import ForceOfflineDialog, UserListView


@pytest.fixture
def user_list(qtbot, monkeypatch):
    session = Mock(id="session-1", user_id="100")
    monkeypatch.setattr(
        "view.custom_ui_components.remote_client.views.base_view.SessionFactory.instance",
        Mock(return_value=Mock(get_session=Mock(return_value=session))))
    service = Mock()
    controller = ClientController(service, False, Mock())
    view = UserListView(session.id, controller)
    qtbot.addWidget(view)
    return view, controller, service, session


def response(payload, code="OK", error="", request_id=None):
    return json.dumps({
        "requestId": request_id,
        "responseCode": code,
        "errorMessage": error,
        "payload": base64.b64encode(json.dumps(payload).encode()).decode(),
    }).encode()


def test_user_list_request_and_online_styling(user_list):
    view, controller, service, session = user_list
    view.refresh()
    service.request_all_users_with_status.assert_called_once_with(session.id, ANY)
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


@pytest.mark.parametrize("payload", [
    {}, [None], [{"username": "Invalid", "status": True}],
    [{"username": "Invalid", "status": "ONLINE", "superAdmin": "true"}],
])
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
    view, controller, service, session = user_list
    controller.register_user_list_session(session)
    assert session.network.add_message_listener.call_count == 3
    list_callback, disconnect_callback, _ = [
        call.args[1] for call in session.network.add_message_listener.call_args_list]
    view.refresh()
    request_id = service.request_all_users_with_status.call_args.args[1]
    list_callback(response([], request_id=request_id))
    assert view.status_label.text() == "No users found"
    disconnect_callback(response({"disconnected": [], "banned": [], "notFound": [3]}))
    assert view.status_label.text() == "Forced 0 user(s) offline, 1 not found"


def test_list_responses_are_correlated_and_ignore_stale_or_other_requests(user_list):
    view, controller, service, session = user_list
    list_callback = session.network.add_message_listener.call_args_list[0].args[1]
    controller.get_all_users_with_status(session.id)
    first = service.request_all_users_with_status.call_args.args[1]
    controller.get_all_users_with_status(session.id)
    latest = service.request_all_users_with_status.call_args.args[1]
    assert first != latest
    list_callback(response([{"username": "Old", "status": "ONLINE"}], request_id=first))
    list_callback(response([{"username": "Picker", "status": "ONLINE"}], request_id="recipient-picker"))
    assert view.users_table.rowCount() == 0
    list_callback(response([{"username": "Current", "status": "OFFLINE"}], request_id=latest))
    list_callback(response([{"username": "Old", "status": "ONLINE"}], request_id=first))
    assert view.users_table.item(0, 0).text() == "Current"


def test_presence_push_refreshes_only_visible_matching_session_and_preserves_selection(user_list, qtbot):
    view, controller, service, session = user_list
    callback = session.network.add_message_listener.call_args_list[2].args[1]
    matcher = session.network.add_message_listener.call_args_list[2].args[0]
    push = json.dumps({"originator": "AdminComponent", "targetAction": "USER_STATUS_CHANGED",
                       "processingKey": "no_reply"})
    assert matcher.matches(push)
    assert not matcher.matches(json.dumps({"targetAction": "USER_STATUS_CHANGED"}))
    callback(push)
    qtbot.wait(10)
    service.request_all_users_with_status.assert_not_called()
    view.show()
    load_mixed_users(controller, session)
    select_rows(view, 0, 2)
    controller.user_status_changed.emit("another-session")
    callback(push)
    qtbot.waitUntil(lambda: service.request_all_users_with_status.call_count == 1)
    assert view.users_table.rowCount() == 3
    controller.received_users_with_status(session.id, response([
        {"id": 9, "username": "Other Online", "status": "ONLINE"},
        {"id": 7, "username": "Online User", "status": "OFFLINE"},
    ]))
    assert {view.users_table.item(index.row(), 0).text()
            for index in view.users_table.selectionModel().selectedRows()} == {"Online User", "Other Online"}
    assert view.selected_online_users() == [(9, "Other Online")]


def test_visible_polling_coalesces_pending_refreshes_and_stops_when_hidden(user_list):
    view, controller, service, session = user_list
    view.show()
    load_mixed_users(controller, session)
    select_rows(view, 0)
    assert view._refresh_timer.isActive()
    view._refresh_timer.timeout.emit()
    view._refresh_timer.timeout.emit()
    view.refresh_if_visible(session.id)
    assert service.request_all_users_with_status.call_count == 1
    controller.received_users_with_status(session.id, response([
        {"id": 7, "username": "Online User", "status": "OFFLINE"}]))
    assert service.request_all_users_with_status.call_count == 2
    assert view.users_table.item(0, 0).isSelected()
    assert not view.force_offline_button.isEnabled()
    controller.received_users_with_status(session.id, response([
        {"id": 7, "username": "Online User", "status": "ONLINE"}]))
    assert service.request_all_users_with_status.call_count == 2
    assert view.force_offline_button.isEnabled()
    view.hide()
    assert not view._refresh_timer.isActive()
    controller.user_status_changed.emit(session.id)
    assert service.request_all_users_with_status.call_count == 2


def test_timed_out_poll_reports_error_and_retries_without_accepting_stale_response(user_list):
    view, _, service, session = user_list
    view.show()
    callback = session.network.add_message_listener.call_args_list[0].args[1]
    view._refresh_timer.timeout.emit()
    first = service.request_all_users_with_status.call_args.args[1]
    view._refresh_timer.timeout.emit()
    view._request_timeout.timeout.emit()
    assert view.status_label.text() == "Unable to load users: Request timed out"
    view._refresh_timer.timeout.emit()
    latest = service.request_all_users_with_status.call_args.args[1]
    assert latest != first
    callback(response([{"username": "Old", "status": "ONLINE"}], request_id=first))
    assert view.users_table.rowCount() == 0
    callback(response([{"username": "Current", "status": "OFFLINE"}], request_id=latest))
    assert view.users_table.item(0, 0).text() == "Current"


def load_mixed_users(controller, session):
    controller.received_users_with_status(session.id, response([
        {"id": 7, "username": "Online User", "status": "ONLINE"},
        {"id": 8, "username": "Offline User", "status": "OFFLINE"},
        {"id": 9, "username": "Other Online", "status": "ONLINE"},
    ]))


def select_rows(view, *rows):
    view.users_table.clearSelection()
    for row in rows:
        view.users_table.selectionModel().select(
            view.users_table.model().index(row, 0),
            QtCore.QItemSelectionModel.SelectionFlag.Select | QtCore.QItemSelectionModel.SelectionFlag.Rows)


def test_force_offline_button_only_enabled_for_online_selection(user_list):
    view, controller, _, session = user_list
    load_mixed_users(controller, session)
    assert not view.force_offline_button.isEnabled()
    select_rows(view, 1)
    assert not view.force_offline_button.isEnabled()
    select_rows(view, 0, 1, 2)
    assert view.force_offline_button.isEnabled()
    assert view.selected_online_users() == [(7, "Online User"), (9, "Other Online")]


def test_force_offline_disables_protected_and_mixed_selections(user_list):
    view, controller, service, session = user_list
    session.user_id = "7"
    controller.received_users_with_status(session.id, response([
        {"id": 7, "username": "Self", "status": "ONLINE", "superAdmin": False},
        {"id": 8, "username": "Admin", "status": "ONLINE", "superAdmin": True},
        {"id": 9, "username": "Member", "status": "ONLINE", "superAdmin": False},
        {"id": 10, "username": "Offline Admin", "status": "OFFLINE", "superAdmin": True},
    ]))
    for selected in ((0,), (1,), (0, 2), (1, 2), (2, 3)):
        select_rows(view, *selected)
        assert not view.force_offline_button.isEnabled()
        view.force_selected_offline()
    service.request_disconnect_users.assert_not_called()
    select_rows(view, 2)
    assert view.force_offline_button.isEnabled()


@pytest.mark.parametrize("ban", [False, True])
def test_force_offline_confirms_and_sends_request(user_list, monkeypatch, ban):
    view, controller, service, session = user_list
    load_mixed_users(controller, session)
    select_rows(view, 0, 1, 2)
    shown = {}

    def accept(dialog):
        shown["users"] = [dialog.users_list.item(i).text() for i in range(dialog.users_list.count())]
        dialog.ban_checkbox.setChecked(ban)
        return QtWidgets.QDialog.DialogCode.Accepted

    monkeypatch.setattr(ForceOfflineDialog, "exec", accept)
    view.force_offline_button.click()
    assert shown["users"] == ["Online User", "Other Online"]
    service.request_disconnect_users.assert_called_once_with(session.id, [7, 9], ban)


def test_force_offline_cancel_sends_nothing(user_list, monkeypatch):
    view, controller, service, session = user_list
    load_mixed_users(controller, session)
    select_rows(view, 0)
    monkeypatch.setattr(ForceOfflineDialog, "exec", lambda dialog: QtWidgets.QDialog.DialogCode.Rejected)
    view.force_offline_button.click()
    service.request_disconnect_users.assert_not_called()


def test_force_offline_result_refreshes_and_reports(user_list):
    view, controller, service, session = user_list
    controller.received_disconnect_users(
        session.id, response({"disconnected": [7], "banned": [7], "notFound": []}))
    service.request_all_users_with_status.assert_called_once_with(session.id, ANY)
    assert view.status_label.text() == "Forced 1 user(s) offline, banned 1"
    controller.received_users_with_status(session.id, response([
        {"id": 7, "username": "Online User", "status": "OFFLINE"}]))
    assert view.status_label.text() == "Forced 1 user(s) offline, banned 1 - 1 users"
    controller.received_users_with_status(session.id, response([
        {"id": 7, "username": "Online User", "status": "OFFLINE"}]))
    assert view.status_label.text() == "Forced 1 user(s) offline, banned 1 - 1 users"
    view.refresh()
    controller.received_users_with_status(session.id, response([]))
    assert view.status_label.text() == "No users found"


def test_force_offline_errors_keep_table(user_list):
    view, controller, service, session = user_list
    load_mixed_users(controller, session)
    controller.received_disconnect_users(session.id, json.dumps(
        {"responseCode": "NOT_AUTHORIZED", "payload": ""}).encode())
    assert view.status_label.text() == \
        "Unable to force users offline: Only super admins can force users offline"
    # The server base64-encodes error text in the payload, exactly as it arrives on the wire.
    encoded = base64.b64encode(b"You cannot force yourself offline").decode("ascii")
    controller.received_disconnect_users(session.id, json.dumps(
        {"responseCode": "BAD_REQUEST", "payload": encoded}).encode())
    assert view.status_label.text() == "Unable to force users offline: You cannot force yourself offline"
    controller.received_disconnect_users(session.id, json.dumps(
        {"responseCode": "BAD_REQUEST", "payload": "Plain text error"}).encode())
    assert view.status_label.text() == "Unable to force users offline: Plain text error"
    assert view.users_table.rowCount() == 3
    service.request_all_users_with_status.assert_not_called()


def test_user_list_shows_avatars_and_requests_missing_ones(user_list, monkeypatch):
    from PyQt6 import QtGui
    from utils.avatar import encode_avatar_image
    view, controller, service, session = user_list
    image = QtGui.QImage(32, 32, QtGui.QImage.Format.Format_RGB32)
    image.fill(QtGui.QColor("#0000ff"))
    requested = []
    monkeypatch.setattr(controller, "request_user_avatars", lambda *args: requested.append(args))
    view.refresh()
    controller.received_users_with_status(session.id, response([
        {"id": 5, "username": "Ada Lovelace", "status": "ONLINE"},
        {"id": 6, "username": "bob", "status": "OFFLINE"},
        {"username": "no id", "status": "OFFLINE"},
    ]))
    assert requested == [(session.id, [5, 6])]
    table = view.users_table
    assert not table.item(0, 0).icon().isNull()
    controller.avatars_model.update(session.id, {5: encode_avatar_image(image)})
    shown = table.item(0, 0).icon().pixmap(24, 24).toImage()
    assert shown.pixelColor(shown.width() // 2, shown.height() // 2) == QtGui.QColor("#0000ff")
    controller.avatars_model.update("another-session", {6: "x"})
    view.show_avatars("another-session")


def test_user_list_survives_avatar_request_failures(user_list, monkeypatch):
    view, controller, service, session = user_list
    monkeypatch.setattr(controller, "request_user_avatars", Mock(side_effect=RuntimeError("offline")))
    view.refresh()
    controller.received_users_with_status(session.id, response([{"id": 5, "username": "Ada", "status": "ONLINE"}]))
    assert view.users_table.rowCount() == 1
    controller.received_users_with_status(session.id, response([]))
    assert view.status_label.text() == "No users found"
