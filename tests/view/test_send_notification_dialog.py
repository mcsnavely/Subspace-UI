# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json
from unittest.mock import Mock

import pytest
from PyQt6 import QtCore, QtWidgets

from tests.base_server_test_with_ui import BaseServerTestWithUi
from utils.utilities import decode_and_parse
from view.custom_ui_components.notifications.notification_widget import NotificationsDash
from view.custom_ui_components.remote_client.views.notification_view import NotificationView


class TestSendNotificationDialog(BaseServerTestWithUi):
    @staticmethod
    def respond(controller, request_id, code="OK", payload=None, error=""):
        controller.received_compose_response(json.dumps({
            "requestId": request_id, "responseCode": code, "errorMessage": error,
            "payload": base64.b64encode(json.dumps(payload).encode()).decode() if payload is not None else "",
        }).encode())

    @pytest.mark.parametrize("client_tab", [False, True])
    def test_send_to_online_and_offline_users_from_both_surfaces(
            self, qtbot, context, monkeypatch, client_tab):
        session = context.get_local_session()
        controller = context.get_controller("notification_controller")
        send = Mock()
        monkeypatch.setattr(session.network, "send_bytes", send)
        if client_tab:
            view = NotificationView(session.id, controller, Mock())
            dash = view.notifications_dash
        else:
            view = dash = NotificationsDash(session.id, controller)
        qtbot.addWidget(view)
        view.show()
        dash.compose_button.click()
        dialog = dash.compose_dialog
        qtbot.waitUntil(lambda: send.call_count == 1)
        request = json.loads(send.call_args.args[0])
        assert request["targetAction"] == "GET_ALL_USERS_WITH_STATUS"
        self.respond(controller, request["requestId"], payload=[
            {"id": 12, "username": "Online User", "status": "ONLINE"},
            {"id": 13, "username": "Offline User", "status": "OFFLINE"}])
        assert dialog.recipients.count() == 2
        for row in range(2):
            dialog.recipients.item(row).setCheckState(QtCore.Qt.CheckState.Checked)
        dialog.search.setText("Offline")
        assert dialog.recipients.item(0).isHidden()
        assert not dialog.recipients.item(1).isHidden()
        subject = 'A "quoted" subject'
        message = "Hello,\nBoth users receive this: \\ and \u00e9"
        dialog.subject.setText(subject)
        dialog.message.setPlainText(message)
        dialog.send_button.click()
        request = json.loads(send.call_args.args[0])
        assert request["targetAction"] == "CREATE_NOTIFICATION"
        assert decode_and_parse(request["payload"]) == {
            "id": 0, "fromUserId": int(session.user_id), "toUserId": 12,
            "additionalRecipients": [13], "subject": subject, "message": message, "unread": True}
        assert not dialog.send_button.isEnabled()
        self.respond(controller, "unrelated-request")
        assert dialog.status.text() == "Sending..."
        self.respond(controller, request["requestId"], code="NOT_AUTHORIZED", error="Permission denied")
        assert dialog.subject.text() == subject
        assert dialog.message.toPlainText() == message
        assert "Permission denied" in dialog.status.text()
        assert dialog.send_button.isEnabled()
        assert dialog.isVisible()
        dialog.send_button.click()
        retry = json.loads(send.call_args.args[0])
        assert retry["requestId"] != request["requestId"]
        self.respond(controller, retry["requestId"])
        assert not dialog.isVisible()
        assert dialog.subject.text() == ""
        assert dialog.message.toPlainText() == ""
        assert all(dialog.recipients.item(row).checkState() == QtCore.Qt.CheckState.Unchecked
                   for row in range(dialog.recipients.count()))
        calls = send.call_count
        dash.compose_button.click()
        assert dash.compose_dialog is dialog
        assert dialog.isVisible()
        assert send.call_count == calls + 1
        reload = json.loads(send.call_args.args[0])
        assert reload["targetAction"] == "GET_ALL_USERS_WITH_STATUS"
        assert dialog.status.text() == "Loading users..."

    def test_compose_validation_timeout_and_recipient_reload(self, qtbot, context, monkeypatch):
        session = context.get_local_session()
        controller = context.get_controller("notification_controller")
        send = Mock()
        monkeypatch.setattr(session.network, "send_bytes", send)
        dash = NotificationsDash(session.id, controller)
        qtbot.addWidget(dash)
        dash.compose_notification()
        dialog = dash.compose_dialog
        qtbot.waitUntil(lambda: send.called)
        request = json.loads(send.call_args.args[0])
        self.respond(controller, request["requestId"], payload=[{"username": "Missing ID", "status": "OFFLINE"}])
        assert "Invalid recipient list" in dialog.status.text()
        dialog.send_button.click()
        assert "Choose at least one recipient" in dialog.status.text()
        assert send.call_count == 1
        dialog.reload_button.click()
        request = json.loads(send.call_args.args[0])
        self.respond(controller, request["requestId"], payload=[
            {"id": 12, "username": "Offline User", "status": "OFFLINE"}])
        dialog.recipients.item(0).setCheckState(QtCore.Qt.CheckState.Checked)
        dialog.subject.setText("Draft")
        dialog.message.setPlainText("Keep me")
        dialog.send_button.click()
        request = json.loads(send.call_args.args[0])
        dialog.timed_out()
        assert "Delivery is unknown" in dialog.status.text()
        assert dialog.subject.text() == "Draft"
        assert dialog.message.toPlainText() == "Keep me"
        self.respond(controller, request["requestId"])
        assert dialog.subject.text() == "Draft"
        dialog.reject()
        assert not dialog.isVisible()

    def test_send_service_uses_selected_remote_session_and_deduplicates_recipients(
            self, qtbot, context, monkeypatch):
        from controller.services.session.session_factory import SessionFactory

        factory = SessionFactory.instance()
        remote_id = factory.create_session(
            "127.0.0.1", 12345, "22", "Remote User", "", False, context.message_container)
        remote = factory.get_session(remote_id)
        local_send = Mock()
        remote_send = Mock()
        monkeypatch.setattr(context.get_local_session().network, "send_bytes", local_send)
        monkeypatch.setattr(remote.network, "send_bytes", remote_send)
        controller = context.get_controller("notification_controller")
        controller.send_notification(remote_id, "remote-send", [12, 13, 12], "Subject", "Body")
        local_send.assert_not_called()
        request = json.loads(remote_send.call_args.args[0])
        assert request["requestId"] == "remote-send"
        payload = decode_and_parse(request["payload"])
        assert payload["fromUserId"] == 22
        assert payload["toUserId"] == 12
        assert payload["additionalRecipients"] == [13]
        controller.cancel_compose_request("remote-send")

