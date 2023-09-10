import base64
import json
from time import sleep

from PyQt5.QtWidgets import qApp
from pytestqt.qt_compat import qt_api

from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from tests.base_server_test_with_ui import BaseServerTestWithUi
from tests.view.view_data import REMOTE_ALL_SYSTEMS_PAYLOAD, ALL_REMOTE_SYSTEMS_RESPONSE


class TestRemoteClientWidget(BaseServerTestWithUi):

    def test_get_all_remote_systems(self, qtbot, server_good_logon, widget, main_window, context):
        TestRemoteClientWidget.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: widget.client_button.isEnabled())
        widget.skip_network_timer = True

        qtbot.mouseClick(widget.client_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.client_window.systems_list.count() == 0)

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="get_all_systems", processing_key="no_reply", originator="EventDispatchComponent",
            target_action="GET_ALL_ENTRIES", payload=REMOTE_ALL_SYSTEMS_PAYLOAD, response_code=0))

        qtbot.waitUntil(lambda: widget.client_window.systems_list.count() > 0)
        assert widget.client_window.systems_list.count() == 3

        assert widget.client_window.connect_button.isEnabled() is False
        assert widget.client_window.delete_system_button.isEnabled() is False
        assert widget.client_window.update_system_button.isEnabled() is False
        assert widget.client_window.search_button.isEnabled() is True
        assert widget.client_window.add_system_button.isEnabled() is True

        TestRemoteClientWidget.select_list_box_item(qtbot, widget.client_window.systems_list, 2)

        assert widget.client_window.connect_button.isEnabled() is True
        assert widget.client_window.delete_system_button.isEnabled() is True
        assert widget.client_window.update_system_button.isEnabled() is True
        assert widget.client_window.search_button.isEnabled() is True
        assert widget.client_window.add_system_button.isEnabled() is True

    def test_add_new_remote_system_good(self, qtbot, server_good_logon, widget, main_window, context):
        TestRemoteClientWidget.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: widget.client_button.isEnabled())
        widget.skip_network_timer = True

        qtbot.mouseClick(widget.client_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.client_window.systems_list.count() == 0)

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="get_all_systems", processing_key="no_reply", originator="EventDispatchComponent",
            target_action="GET_ALL_ENTRIES", payload=REMOTE_ALL_SYSTEMS_PAYLOAD, response_code=0))

        qtbot.waitUntil(lambda: widget.client_window.systems_list.count() == 3)

        qtbot.mouseClick(widget.client_window.add_system_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        widget.client_window.add_system_dialog.password_input.setText("pencil")
        widget.client_window.add_system_dialog.user_name_input.setText("wargames")
        widget.client_window.add_system_dialog.user_id_input.setText("100")
        widget.client_window.add_system_dialog.ip_input.setText("localhost")
        widget.client_window.add_system_dialog.name_input.setText("Wizard of War")

        qtbot.mouseClick(widget.client_window.add_system_dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.client_window.systems_list.count() == 3)

        qApp.processEvents()
        qtbot.wait(100)

        add_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "ADD_ENTRY")
                                                               .build())
        assert len(add_messages) > 0
        add_message = add_messages[0].decode("utf-8")
        add_message = json.loads(add_message)
        assert add_message["payload"] is not None
        payload = base64.b64decode(add_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["SystemName"] == "Wizard of War"
        assert payload["IpAddress"] == "localhost"
        assert payload["UserId"] == "100"
        assert payload["UserName"] == "wargames"
        assert payload["Password"] == "pencil"
        assert not widget.client_window.add_system_dialog.isVisible()

    def test_delete_remote_system_good(self, qtbot, server_good_logon, widget, main_window, context):
        TestRemoteClientWidget.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: widget.client_button.isEnabled())
        widget.skip_network_timer = True

        qtbot.mouseClick(widget.client_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.client_window.systems_list.count() == 0)

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="get_all_systems", processing_key="no_reply", originator="EventDispatchComponent",
            target_action="GET_ALL_ENTRIES", payload=REMOTE_ALL_SYSTEMS_PAYLOAD, response_code=0))

        qtbot.waitUntil(lambda: widget.client_window.systems_list.count() == 3)
        TestRemoteClientWidget.select_list_box_item(qtbot, widget.client_window.systems_list, 1)

        qtbot.waitUntil(lambda: widget.client_window.delete_system_button.isEnabled())
        qtbot.mouseClick(widget.client_window.delete_system_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qApp.processEvents()

        delete_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "REMOVE_ENTRY")
                                                               .build())
        assert len(delete_messages) > 0
        delete_message = delete_messages[0].decode("utf-8")
        delete_message = json.loads(delete_message)
        assert delete_message["payload"] is not None
        payload = base64.b64decode(delete_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["AddressBookId"] == 2

    def test_update_remote_system_good(self, qtbot, server_good_logon, widget, main_window, context):
        TestRemoteClientWidget.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: widget.client_button.isEnabled())
        widget.skip_network_timer = True

        qtbot.mouseClick(widget.client_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.client_window.systems_list.count() == 0)

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="get_all_systems", processing_key="no_reply", originator="EventDispatchComponent",
            target_action="GET_ALL_ENTRIES", payload=REMOTE_ALL_SYSTEMS_PAYLOAD, response_code=0))

        qtbot.waitUntil(lambda: widget.client_window.systems_list.count() == 3)
        TestRemoteClientWidget.select_list_box_item(qtbot, widget.client_window.systems_list, 1)

        qtbot.waitUntil(lambda: widget.client_window.update_system_button.isEnabled())
        qtbot.mouseClick(widget.client_window.update_system_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        widget.client_window.update_system_dialog.password_input.setText("pencil")
        widget.client_window.update_system_dialog.user_name_input.setText("wargames")

        qtbot.mouseClick(widget.client_window.update_system_dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.client_window.systems_list.count() == 3)

        qApp.processEvents()
        qtbot.wait(100)

        update_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "UPDATE_ENTRY")
                                                               .build())
        assert len(update_messages) > 0
        update_message = update_messages[0].decode("utf-8")
        update_message = json.loads(update_message)
        assert update_message["payload"] is not None
        payload = base64.b64decode(update_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["RemoteLoginId"] is not None
        assert payload["AddressBookId"] is not None
        assert payload["UserName"] == "wargames"
        assert payload["Password"] == "pencil"
        assert not widget.client_window.add_system_dialog.isVisible()

