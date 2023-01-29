import base64
import json

from PyQt5 import QtGui
from pytestqt.qt_compat import qt_api

from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from tests.base_server_test_with_ui import BaseServerTestWithUi
from tests.view.view_data import NOTIFICATION_EVENT_2, NOTIFICATION_EVENT_3

YELLOW = "#ffff00"


class TestNotificationWidget(BaseServerTestWithUi):

    def test_notification_browse(self, qtbot, server_good_logon, widget, main_window, context):
        TestNotificationWidget.connect_and_login(qtbot, main_window, widget, context)

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="EventDispatchComponent10", processing_key="no_reply", originator="EventDispatchComponent",
            target_action="send", payload=NOTIFICATION_EVENT_2, response_code=0))
        qtbot.waitUntil(
            lambda: widget.notification_button.palette().color(QtGui.QPalette.ButtonText).name() == YELLOW)  # yellow

        qtbot.mouseClick(widget.notification_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
        qtbot.waitUntil(lambda: len(widget.notif_window.notif_list) == 3)
        TestNotificationWidget.verify_listbox(widget.notif_window.notif_list,
                                              ["* Test Subject", "* Request for Access", "* Request for Access"])

        TestNotificationWidget.select_list_box_item(qtbot, widget.notif_window.notif_list, 1)
        assert widget.notif_window.text_area.toPlainText() == "Hi! Would you please grant access to your system?"

        TestNotificationWidget.select_list_box_item(qtbot, widget.notif_window.notif_list, 0)
        assert widget.notif_window.text_area.toPlainText() == "Hello World!"

    def test_mark_read_on_browse_select(self, qtbot, server_good_logon, widget, main_window, context):
        TestNotificationWidget.connect_and_login(qtbot, main_window, widget, context)

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="EventDispatchComponent10", processing_key="no_reply", originator="EventDispatchComponent",
            target_action="send", payload=NOTIFICATION_EVENT_2, response_code=0))
        qtbot.waitUntil(
            lambda: widget.notification_button.palette().color(QtGui.QPalette.ButtonText).name() == YELLOW)  # yellow

        qtbot.mouseClick(widget.notification_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
        qtbot.waitUntil(lambda: len(widget.notif_window.notif_list) == 3)
        TestNotificationWidget.verify_listbox(widget.notif_window.notif_list,
                                              ["* Test Subject", "* Request for Access", "* Request for Access"])

        size_before = len(server_good_logon.get_received_messages())
        TestNotificationWidget.select_list_box_item(qtbot, widget.notif_window.notif_list, 1)
        qtbot.waitUntil(lambda: len(server_good_logon.get_received_messages()) > size_before + 2)
        mark_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                                .having("targetAction", "MARK_NOTIFICATIONS")
                                                                .build())
        assert widget.notif_window.text_area.toPlainText() == "Hi! Would you please grant access to your system?"

        assert len(mark_messages) == 2
        mark_message = json.loads(mark_messages[0])
        mark_payload = base64.b64decode(mark_message["payload"])
        mark_payload = mark_payload.decode("utf-8")
        mark_payload = json.loads(mark_payload)

        assert mark_payload["Notifications"][0]["Id"] == 1
        assert mark_payload["Notifications"][0]["ToUserId"] == 8
        assert not mark_payload["Notifications"][0]["Unread"]

        mark_message = json.loads(mark_messages[1])
        mark_payload = base64.b64decode(mark_message["payload"])
        mark_payload = mark_payload.decode("utf-8")
        mark_payload = json.loads(mark_payload)

        assert mark_payload["Notifications"][0]["Id"] == 2
        assert mark_payload["Notifications"][0]["ToUserId"] == 8
        assert not mark_payload["Notifications"][0]["Unread"]

    def test_mark_unread_button(self, qtbot, server_good_logon, widget, main_window, context):
        TestNotificationWidget.connect_and_login(qtbot, main_window, widget, context)

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="EventDispatchComponent10", processing_key="no_reply", originator="EventDispatchComponent",
            target_action="send", payload=NOTIFICATION_EVENT_3, response_code=0))
        qtbot.waitUntil(
            lambda: widget.notification_button.palette().color(QtGui.QPalette.ButtonText).name() == YELLOW)  # yellow

        qtbot.mouseClick(widget.notification_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
        qtbot.waitUntil(lambda: len(widget.notif_window.notif_list) == 2)
        TestNotificationWidget.verify_listbox(widget.notif_window.notif_list, ["Test Subject", "* Request for Access"])

        size_before = len(server_good_logon.get_received_messages())
        TestNotificationWidget.select_list_box_item(qtbot, widget.notif_window.notif_list, 0)
        qtbot.mouseClick(widget.notif_window.mark_unread_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
        qtbot.waitUntil(lambda: len(server_good_logon.get_received_messages()) > size_before + 1)
        mark_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                                .having("targetAction", "MARK_NOTIFICATIONS")
                                                                .build())
        assert len(widget.notif_window.text_area.toPlainText()) == 87
        assert len(mark_messages) == 1
        mark_message = json.loads(mark_messages[0])
        mark_payload = base64.b64decode(mark_message["payload"])
        mark_payload = mark_payload.decode("utf-8")
        mark_payload = json.loads(mark_payload)

        assert mark_payload["Notifications"][0]["Id"] == 1
        assert mark_payload["Notifications"][0]["ToUserId"] == 8
        assert mark_payload["Notifications"][0]["Unread"]

    def test_delete_notification_button(self, qtbot, server_good_logon, widget, main_window, context):
        TestNotificationWidget.connect_and_login(qtbot, main_window, widget, context)

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="EventDispatchComponent10", processing_key="no_reply", originator="EventDispatchComponent",
            target_action="send", payload=NOTIFICATION_EVENT_3, response_code=0))
        qtbot.waitUntil(
            lambda: widget.notification_button.palette().color(QtGui.QPalette.ButtonText).name() == YELLOW)  # yellow

        qtbot.mouseClick(widget.notification_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
        qtbot.waitUntil(lambda: len(widget.notif_window.notif_list) == 2)
        TestNotificationWidget.verify_listbox(widget.notif_window.notif_list, ["Test Subject", "* Request for Access"])

        size_before = len(server_good_logon.get_received_messages())
        TestNotificationWidget.select_list_box_item(qtbot, widget.notif_window.notif_list, 0)
        qtbot.mouseClick(widget.notif_window.delete_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
        qtbot.waitUntil(lambda: len(server_good_logon.get_received_messages()) > size_before + 1)
        delete_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                                  .having("targetAction", "DELETE_USER_NOTIFICATION")
                                                                  .build())
        assert len(widget.notif_window.text_area.toPlainText()) == 87
        assert len(delete_messages) == 1
        delete_message = json.loads(delete_messages[0])
        delete_payload = base64.b64decode(delete_message["payload"])
        delete_payload = delete_payload.decode("utf-8")
        delete_payload = json.loads(delete_payload)

        assert delete_payload["Id"] == 1
        assert delete_payload["ToUserId"] == 8

    def test_sysop_reject_access_request(self, qtbot, server_good_logon, widget, main_window, context):
        TestNotificationWidget.connect_and_login(qtbot, main_window, widget, context)

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="EventDispatchComponent10", processing_key="no_reply", originator="EventDispatchComponent",
            target_action="send", payload=NOTIFICATION_EVENT_3, response_code=0))
        qtbot.waitUntil(
            lambda: widget.notification_button.palette().color(QtGui.QPalette.ButtonText).name() == YELLOW)  # yellow

        qtbot.mouseClick(widget.notification_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
        qtbot.waitUntil(lambda: len(widget.notif_window.notif_list) == 2)
        TestNotificationWidget.verify_listbox(widget.notif_window.notif_list, ["Test Subject", "* Request for Access"])

        size_before = len(server_good_logon.get_received_messages())
        TestNotificationWidget.select_list_box_item(qtbot, widget.notif_window.notif_list, 0)
        qtbot.mouseClick(widget.notif_window.reject_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
        qtbot.waitUntil(lambda: len(server_good_logon.get_received_messages()) > size_before+1)
        messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                           .having("targetAction", "REGISTRATION_REJECTED")
                                                           .build())
        assert len(messages) == 1
        reject_message = json.loads(messages[0])
        payload = base64.b64decode(reject_message["payload"])
        payload = payload.decode("utf-8")
        payload = json.loads(payload)

        assert payload["NotificationId"] == 1
        fields = payload["Form"]["Fields"]
        assert len(fields) == 3
        assert fields[2]["Value"] == "j.smyth@example.com"

    def test_sysop_approve_access_request(self, qtbot, server_good_logon, widget, main_window, context):
        TestNotificationWidget.connect_and_login(qtbot, main_window, widget, context)

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="EventDispatchComponent10", processing_key="no_reply", originator="EventDispatchComponent",
            target_action="send", payload=NOTIFICATION_EVENT_3, response_code=0))
        qtbot.waitUntil(
            lambda: widget.notification_button.palette().color(QtGui.QPalette.ButtonText).name() == YELLOW)  # yellow

        qtbot.mouseClick(widget.notification_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
        qtbot.waitUntil(lambda: len(widget.notif_window.notif_list) == 2)
        TestNotificationWidget.verify_listbox(widget.notif_window.notif_list, ["Test Subject", "* Request for Access"])

        size_before = len(server_good_logon.get_received_messages())
        TestNotificationWidget.select_list_box_item(qtbot, widget.notif_window.notif_list, 0)
        qtbot.mouseClick(widget.notif_window.approve_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
        qtbot.waitUntil(lambda: len(server_good_logon.get_received_messages()) > size_before+1)
        messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                           .having("targetAction", "REGISTRATION_ACCEPTED")
                                                           .build())
        assert len(messages) == 1
        reject_message = json.loads(messages[0])
        payload = base64.b64decode(reject_message["payload"])
        payload = payload.decode("utf-8")
        payload = json.loads(payload)

        assert payload["NotificationId"] == 1
        fields = payload["Form"]["Fields"]
        assert len(fields) == 3
        assert fields[2]["Value"] == "j.smyth@example.com"
