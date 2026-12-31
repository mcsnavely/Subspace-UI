# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json
from time import sleep
from types import SimpleNamespace
from unittest.mock import Mock

from PyQt6 import QtGui, QtWidgets
from PyQt6.QtTest import QSignalSpy
from pytestqt.qt_compat import qt_api

from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from tests.base_server_test_with_ui import BaseServerTestWithUi
from tests.view.view_data import NOTIFICATION_EVENT_2, NOTIFICATION_EVENT_3
from utils.utilities import decode_and_parse
from utils.color_scheme import status_color
from view.custom_ui_components.notifications.notification_widget import NotificationsDash



class TestNotificationWidget(BaseServerTestWithUi):

    def test_content_is_read_only_and_selection_actions_require_a_selection(self, qtbot, context):
        session = context.get_local_session()
        dash = NotificationsDash(session.id, context.get_controller("notification_controller"))
        qtbot.addWidget(dash)

        assert dash.text_area.isReadOnly()
        assert dash.delete_button.isHidden()
        assert dash.mark_unread_button.isHidden()

        dash.show()
        session.notification_model.contents = [
            SimpleNamespace(id=1, subject="Read notification", unread=False, message="Body")]
        dash.notification_change()

        assert dash.notif_list.currentItem() is not None
        assert not dash.delete_button.isHidden()
        assert not dash.mark_unread_button.isHidden()

        dash.notif_list.setCurrentRow(-1)
        assert dash.delete_button.isHidden()
        assert dash.mark_unread_button.isHidden()

    def test_notification_actions_are_compact_icons_below_content(self, qtbot, context):
        session = context.get_local_session()
        refresh_button = QtWidgets.QToolButton()
        refresh_button.setIcon(QtWidgets.QApplication.style().standardIcon(
            QtWidgets.QStyle.StandardPixmap.SP_BrowserReload))
        refresh_button.setIconSize(qt_api.QtCore.QSize(18, 18))
        refresh_button.setFixedSize(26, 26)
        dash = NotificationsDash(
            session.id, context.get_controller("notification_controller"), refresh_button=refresh_button)
        qtbot.addWidget(dash)
        dash.resize(720, 300)
        dash.show()
        session.notification_model.contents = [
            SimpleNamespace(id=1, subject="Read notification", unread=False, message="Body")]
        dash.notification_change()
        qt_api.QtWidgets.QApplication.processEvents()

        buttons = (
            dash.compose_button,
            dash.delete_button,
            dash.mark_unread_button,
            dash.refresh_button,
        )
        assert [button.toolTip() for button in buttons[:3]] == [
            "New Notification", "Delete notification", "Mark unread"]
        assert all(isinstance(button, QtWidgets.QToolButton) for button in buttons)
        assert all((button.width(), button.height()) == (26, 26) for button in buttons[:3])
        assert all(not button.icon().isNull() for button in buttons)
        assert all((button.iconSize().width(), button.iconSize().height()) == (18, 18)
                   for button in buttons)
        assert not dash.refresh_button.icon().isNull()
        assert all(button.geometry().top() >= dash.text_area.geometry().bottom() for button in buttons)
        assert max(button.y() for button in buttons) - min(button.y() for button in buttons) <= 1

    def test_hidden_dashboard_does_not_mark_notifications_read(self, qtbot, context, monkeypatch):
        session = context.get_local_session()
        controller = context.get_controller("notification_controller")
        mark = Mock()
        monkeypatch.setattr(controller, "mark_notification", mark)
        monkeypatch.setattr(controller, "request_notifications", Mock())
        dash = NotificationsDash(session.id, controller)
        qtbot.addWidget(dash)
        session.notification_model.contents = [
            SimpleNamespace(id=1, subject="Unread", unread=True, message="Notification body")]
        dash.notification_change()
        assert not dash.isVisible()
        mark.assert_not_called()

        dash.show()
        qt_api.QtWidgets.QApplication.processEvents()
        mark.assert_called_once_with(session.id, 1, session.user_id, False)
        assert dash.text_area.toPlainText() == "Notification body"

    def test_chat_invitation_exposes_join_and_ignore_actions(self, qtbot, context):
        session = context.get_local_session()
        session.notification_model.contents = [SimpleNamespace(
            id=15,
            subject="Chat Room Invitation",
            unread=False,
            message=json.dumps({
                "type": "chat_invite",
                "roomId": 12,
                "roomName": "General",
                "actions": ["JOIN_ROOM", "IGNORE_ROOM_INVITE"],
            }),
        )]
        dash = NotificationsDash(
            session.id, context.get_controller("notification_controller"), show_chat_actions=True)
        qtbot.addWidget(dash)
        dash.show()
        dash.notification_change()
        join_spy = QSignalSpy(dash.chat_invite_join_requested)
        ignore_spy = QSignalSpy(dash.chat_invite_ignore_requested)

        assert dash.join_chat_room_button.isVisible()
        assert dash.ignore_chat_invite_button.isVisible()
        qtbot.mouseClick(dash.join_chat_room_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        assert len(join_spy) == 1
        assert join_spy[0] == [session.id, "12", "15"]

        dash.enable_chat_invite_actions()
        qtbot.mouseClick(dash.ignore_chat_invite_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        assert len(ignore_spy) == 1
        assert ignore_spy[0] == [session.id, "12", "15"]

    @staticmethod
    def wait_for_notif_list_count(qtbot, widget, context, expected_count):
        qtbot.waitUntil(lambda: len(context.get_local_session().notification_model.contents or []) == expected_count)
        widget.notif_window.notification_change()
        qt_api.QtWidgets.QApplication.processEvents()
        qtbot.waitUntil(lambda: len(widget.notif_window.notif_list) == expected_count)

    def test_notification_browse(self, qtbot, server_good_logon, widget, main_window, context):
        TestNotificationWidget.connect_and_login(qtbot, main_window, widget, context)

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="EventDispatchComponent10", processing_key="no_reply", originator="EventComponent",
            target_action="send", payload=NOTIFICATION_EVENT_2, response_code="OK"))
        qtbot.waitUntil(
            lambda: widget.notification_indicator.palette().color(QtGui.QPalette.ColorRole.WindowText).name() == status_color("attention").name())

        sleep(1)
        qtbot.mouseClick(widget.refresh_notifications_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
        TestNotificationWidget.wait_for_notif_list_count(qtbot, widget, context, 3)
        TestNotificationWidget.verify_listbox(widget.notif_window.notif_list,
                                              ["* Test Subject", "* Request for Access", "* Request for Access"])

        TestNotificationWidget.select_list_box_item(qtbot, widget.notif_window.notif_list, 1)
        assert widget.notif_window.text_area.toPlainText() == "Hi! Would you please grant access to your system?"

        TestNotificationWidget.select_list_box_item(qtbot, widget.notif_window.notif_list, 0)
        assert widget.notif_window.text_area.toPlainText() == "Hello World!"

    def test_mark_read_on_browse_select(self, qtbot, server_good_logon, widget, main_window, context):
        TestNotificationWidget.connect_and_login(qtbot, main_window, widget, context)

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="EventDispatchComponent10", processing_key="no_reply", originator="EventComponent",
            target_action="send", payload=NOTIFICATION_EVENT_2, response_code="OK"))
        qtbot.waitUntil(
            lambda: widget.notification_indicator.palette().color(QtGui.QPalette.ColorRole.WindowText).name() == status_color("attention").name())
        qtbot.mouseClick(widget.refresh_notifications_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
        TestNotificationWidget.wait_for_notif_list_count(qtbot, widget, context, 3)
        TestNotificationWidget.verify_listbox(widget.notif_window.notif_list,
                                              ["* Test Subject", "* Request for Access", "* Request for Access"])
        size_before = len(server_good_logon.get_received_messages())
        TestNotificationWidget.select_list_box_item(qtbot, widget.notif_window.notif_list, 1)
        qtbot.waitUntil(lambda: len(server_good_logon.get_received_messages()) >= size_before + 2)
        mark_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                                .having("targetAction", "MARK_NOTIFICATION")
                                                                .build())
        assert widget.notif_window.text_area.toPlainText() == "Hi! Would you please grant access to your system?"

        assert len(mark_messages) == 2
        mark_message = json.loads(mark_messages[0])
        mark_payload = base64.b64decode(mark_message["payload"])
        mark_payload = mark_payload.decode("utf-8")
        mark_payload = json.loads(mark_payload)

        assert mark_payload["id"] == 1
        assert mark_payload["toUserId"] == int(context.get_local_session().user_id)
        assert not mark_payload["unread"]

        mark_message = json.loads(mark_messages[1])
        mark_payload = base64.b64decode(mark_message["payload"])
        mark_payload = mark_payload.decode("utf-8")
        mark_payload = json.loads(mark_payload)

        assert mark_payload["id"] == 2
        assert mark_payload["toUserId"] == int(context.get_local_session().user_id)
        assert not mark_payload["unread"]

    def test_mark_unread_button(self, qtbot, server_good_logon, widget, main_window, context):
        TestNotificationWidget.connect_and_login(qtbot, main_window, widget, context)

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="EventDispatchComponent10", processing_key="no_reply", originator="EventComponent",
            target_action="send", payload=NOTIFICATION_EVENT_3, response_code="OK"))
        qtbot.waitUntil(
            lambda: widget.notification_indicator.palette().color(QtGui.QPalette.ColorRole.WindowText).name() == status_color("attention").name())

        qtbot.mouseClick(widget.refresh_notifications_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
        TestNotificationWidget.wait_for_notif_list_count(qtbot, widget, context, 2)
        TestNotificationWidget.verify_listbox(widget.notif_window.notif_list, ["Test Subject", "* Request for Access"])

        size_before = len(server_good_logon.get_received_messages())
        TestNotificationWidget.select_list_box_item(qtbot, widget.notif_window.notif_list, 0)
        qtbot.mouseClick(widget.notif_window.mark_unread_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
        qtbot.waitUntil(lambda: len(server_good_logon.get_received_messages()) >= size_before + 1)
        mark_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                                .having("targetAction", "MARK_NOTIFICATION")
                                                                .build())
        assert len(widget.notif_window.text_area.toPlainText()) == 87
        assert len(mark_messages) == 1
        mark_message = json.loads(mark_messages[0])
        mark_payload = decode_and_parse(mark_message["payload"])
        # mark_payload = mark_payload.decode("utf-8")
        # mark_payload = json.loads(mark_payload)

        assert mark_payload["id"] == 1
        assert mark_payload["toUserId"] == int(context.get_local_session().user_id)
        assert mark_payload["unread"]

    def test_delete_notification_button(self, qtbot, server_good_logon, widget, main_window, context):
        TestNotificationWidget.connect_and_login(qtbot, main_window, widget, context)

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="EventDispatchComponent10", processing_key="no_reply", originator="EventComponent",
            target_action="send", payload=NOTIFICATION_EVENT_3, response_code="OK"))
        qtbot.waitUntil(
            lambda: widget.notification_indicator.palette().color(QtGui.QPalette.ColorRole.WindowText).name() == status_color("attention").name())

        qtbot.mouseClick(widget.refresh_notifications_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
        TestNotificationWidget.wait_for_notif_list_count(qtbot, widget, context, 2)
        TestNotificationWidget.verify_listbox(widget.notif_window.notif_list, ["Test Subject", "* Request for Access"])

        size_before = len(server_good_logon.get_received_messages())
        TestNotificationWidget.select_list_box_item(qtbot, widget.notif_window.notif_list, 0)
        qtbot.mouseClick(widget.notif_window.delete_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
        qtbot.waitUntil(lambda: len(server_good_logon.get_received_messages()) >= size_before + 1)
        delete_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                                  .having("targetAction", "DELETE_USER_NOTIFICATION")
                                                                  .build())
        assert len(widget.notif_window.text_area.toPlainText()) == 87
        assert len(delete_messages) == 1
        delete_message = json.loads(delete_messages[0])
        delete_payload = decode_and_parse(delete_message["payload"])

        assert delete_payload["id"] == 1
        assert delete_payload["toUserId"] == int(context.get_local_session().user_id)

    def test_sysop_reject_access_request(self, qtbot, server_good_logon, widget, main_window, context):
        TestNotificationWidget.connect_and_login(qtbot, main_window, widget, context)

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="EventDispatchComponent10", processing_key="no_reply", originator="EventComponent",
            target_action="send", payload=NOTIFICATION_EVENT_3, response_code="OK"))
        qtbot.waitUntil(
            lambda: widget.notification_indicator.palette().color(QtGui.QPalette.ColorRole.WindowText).name() == status_color("attention").name())

        qtbot.mouseClick(widget.refresh_notifications_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
        TestNotificationWidget.wait_for_notif_list_count(qtbot, widget, context, 2)
        TestNotificationWidget.verify_listbox(widget.notif_window.notif_list, ["Test Subject", "* Request for Access"])

        size_before = len(server_good_logon.get_received_messages())
        TestNotificationWidget.select_list_box_item(qtbot, widget.notif_window.notif_list, 0)
        qtbot.mouseClick(widget.notif_window.reject_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
        qtbot.waitUntil(lambda: len(server_good_logon.get_received_messages()) >= size_before + 1)
        messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                           .having("targetAction", "REGISTRATION_REJECTED")
                                                           .build())
        assert len(messages) == 1
        reject_message = json.loads(messages[0])
        payload = base64.b64decode(reject_message["payload"])
        payload = payload.decode("utf-8")
        payload = json.loads(payload)

        assert payload["notificationId"] == 1
        fields = payload["form"]["fields"]
        assert len(fields) == 3
        assert fields[2]["value"] == "j.smyth@example.com"

    def test_sysop_approve_access_request(self, qtbot, server_good_logon, widget, main_window, context):
        TestNotificationWidget.connect_and_login(qtbot, main_window, widget, context)

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="EventDispatchComponent10", processing_key="no_reply", originator="EventComponent",
            target_action="send", payload=NOTIFICATION_EVENT_3, response_code="OK"))
        qtbot.waitUntil(
            lambda: widget.notification_indicator.palette().color(QtGui.QPalette.ColorRole.WindowText).name() == status_color("attention").name())

        qtbot.mouseClick(widget.refresh_notifications_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
        TestNotificationWidget.wait_for_notif_list_count(qtbot, widget, context, 2)
        TestNotificationWidget.verify_listbox(widget.notif_window.notif_list, ["Test Subject", "* Request for Access"])

        size_before = len(server_good_logon.get_received_messages())
        TestNotificationWidget.select_list_box_item(qtbot, widget.notif_window.notif_list, 0)
        qtbot.mouseClick(widget.notif_window.approve_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
        qtbot.waitUntil(lambda: len(server_good_logon.get_received_messages()) >= size_before + 1)
        messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                           .having("targetAction", "REGISTRATION_ACCEPTED")
                                                           .build())
        assert len(messages) == 1
        reject_message = json.loads(messages[0])
        payload = base64.b64decode(reject_message["payload"])
        payload = payload.decode("utf-8")
        payload = json.loads(payload)

        assert payload["notificationId"] == 1
        fields = payload["form"]["fields"]
        assert len(fields) == 3
        assert fields[2]["value"] == "j.smyth@example.com"
