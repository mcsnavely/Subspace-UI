from time import sleep

from PyQt5 import QtGui, Qt
from pytestqt.qt_compat import qt_api

from tests.base_server_test_with_ui import BaseServerTestWithUi
from tests.view.view_data import NOTIFICATION_EVENT_2, PLUGINS_RESPONSE, ACCESS_FORM_ACCEPTED, ACCESS_FORM_RESPONSE, \
    ENCODED_PAYLOAD_RESPONSE
from view.custom_ui_components.network_messages.network_message_viewer import NetworkMessageViewer

YELLOW = "#ffff00"


class TestNetworkMessageViewer(BaseServerTestWithUi):

    def test_message_browse(self, qtbot, server_good_logon, widget, main_window, context):
        TestNetworkMessageViewer.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: not widget.connect_button.isEnabled())
        widget.skip_network_timer = True

        qtbot.mouseClick(widget.messages_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() > 0)

        assert widget.message_viewer.message_list.count() > 1

    def test_message_browse_refresh(self, qtbot, server_good_logon, widget, main_window, context):
        TestNetworkMessageViewer.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: not widget.connect_button.isEnabled())
        widget.skip_network_timer = True

        qtbot.mouseClick(widget.messages_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() > 0)

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="EventDispatchComponent10", processing_key="no_reply", originator="EventComponent",
            target_action="send", payload=NOTIFICATION_EVENT_2, response_code="OK"))
        qtbot.waitUntil(lambda: widget.notification_button.palette().color(QtGui.QPalette.ButtonText).name() == YELLOW)

        qtbot.mouseClick(widget.message_viewer.refresh_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() > 1)

    def test_message_browse_raw_view(self, qtbot, server_good_logon, widget, main_window, context):
        TestNetworkMessageViewer.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: not widget.connect_button.isEnabled())
        widget.skip_network_timer = True

        qtbot.mouseClick(widget.messages_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() > 0)

        TestNetworkMessageViewer.select_list_box_item(qtbot, widget.message_viewer.message_list, 0)
        qtbot.waitUntil(lambda: len(widget.message_viewer.tab_widget.currentWidget().text_area.toPlainText()) > 0)

        TestNetworkMessageViewer.select_list_box_item(qtbot, widget.message_viewer.message_list, 1)
        qtbot.waitUntil(lambda: len(widget.message_viewer.tab_widget.currentWidget().text_area.toPlainText()) > 0)

    def test_message_browse_fields_view_valid_parse(self, qtbot, server_good_logon, widget, main_window, context):
        TestNetworkMessageViewer.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: not widget.connect_button.isEnabled())
        widget.skip_network_timer = True

        qtbot.mouseClick(widget.messages_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() > 0)

        TestNetworkMessageViewer.select_list_box_item(qtbot, widget.message_viewer.message_list, 0)
        qtbot.waitUntil(lambda: len(widget.message_viewer.tab_widget.currentWidget().text_area.toPlainText()) > 0)

        widget.message_viewer.tab_widget.setCurrentIndex(NetworkMessageViewer.FIELDS_TAB)
        qtbot.waitUntil(lambda: widget.message_viewer.tab_widget.currentWidget().fields_table.rowCount() > 0)

        TestNetworkMessageViewer.select_list_box_item(qtbot, widget.message_viewer.message_list, 1)
        qtbot.waitUntil(lambda: widget.message_viewer.tab_widget.currentWidget().fields_table.rowCount() > 0)

    def test_message_browse_fields_view_invalid_parse_switches_to_raw(self, qtbot, server_good_logon, widget, main_window, context):
        TestNetworkMessageViewer.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: not widget.connect_button.isEnabled())
        widget.skip_network_timer = True
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, "Hello World!")

        qtbot.mouseClick(widget.messages_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() > 0)

        TestNetworkMessageViewer.select_list_box_item(qtbot, widget.message_viewer.message_list, 0)
        qtbot.waitUntil(lambda: len(widget.message_viewer.tab_widget.currentWidget().text_area.toPlainText()) > 0)

        sleep(1)
        widget.message_viewer.tab_widget.setCurrentIndex(NetworkMessageViewer.FIELDS_TAB)
        qtbot.waitUntil(lambda: widget.message_viewer.tab_widget.currentWidget().fields_table.rowCount() > 0)

        sleep(1)
        TestNetworkMessageViewer.select_list_box_item(qtbot, widget.message_viewer.message_list, 4)
        qtbot.waitUntil(lambda: widget.message_viewer.tab_widget.currentIndex() == NetworkMessageViewer.RAW_TAB)

    def test_message_browse_fields_view_decode_payload(self, qtbot, server_good_logon, widget, main_window, context):
        TestNetworkMessageViewer.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: not widget.connect_button.isEnabled())
        widget.skip_network_timer = True
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, '{"name": "amltIHNtaXRo"}')

        qtbot.mouseClick(widget.messages_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() > 0)

        sleep(1)
        TestNetworkMessageViewer.select_list_box_item(qtbot, widget.message_viewer.message_list, 4)
        qtbot.waitUntil(lambda: len(widget.message_viewer.tab_widget.currentWidget().text_area.toPlainText()) > 0)

        widget.message_viewer.tab_widget.setCurrentIndex(NetworkMessageViewer.FIELDS_TAB)
        qtbot.waitUntil(lambda: widget.message_viewer.tab_widget.currentIndex() == NetworkMessageViewer.FIELDS_TAB)

        assert widget.message_viewer.decode_checkbox.isChecked()
        assert widget.message_viewer.tab_widget.currentWidget().fields_table.item(0, 0).text() == "name"
        assert widget.message_viewer.tab_widget.currentWidget().fields_table.item(0, 1).text() == "jim smith"

        widget.message_viewer.decode_checkbox.setChecked(False)
        widget.message_viewer.decode_clicked()
        qtbot.waitUntil(lambda: widget.message_viewer.tab_widget.currentWidget().fields_table.item(0, 1).text() == "amltIHNtaXRo")

    def test_message_browse_show_incoming_only(self, qtbot, server_good_logon, widget, main_window, context):
        TestNetworkMessageViewer.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: not widget.connect_button.isEnabled())
        widget.skip_network_timer = True
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, '{"name": "amltIHNtaXRo"}')

        qtbot.mouseClick(widget.messages_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() > 0)

        assert not widget.message_viewer.incoming_checkbox.isChecked()
        assert not widget.message_viewer.outgoing_checkbox.isChecked()
        assert not widget.message_viewer.match_req_resp_checkbox.isChecked()
        assert widget.message_viewer.decode_checkbox.isChecked()

        widget.message_viewer.incoming_checkbox.setChecked(True)
        widget.message_viewer.incoming_checkbox_clicked()
        sleep(1)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() == 2)

        assert widget.message_viewer.incoming_checkbox.isChecked()
        assert not widget.message_viewer.outgoing_checkbox.isChecked()
        assert not widget.message_viewer.match_req_resp_checkbox.isChecked()
        assert widget.message_viewer.decode_checkbox.isChecked()

    def test_message_browse_show_outgoing_only(self, qtbot, server_good_logon, widget, main_window, context):
        TestNetworkMessageViewer.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: not widget.connect_button.isEnabled())
        widget.skip_network_timer = True
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, '{"name": "amltIHNtaXRo"}')

        qtbot.mouseClick(widget.messages_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() > 0)

        assert not widget.message_viewer.incoming_checkbox.isChecked()
        assert not widget.message_viewer.outgoing_checkbox.isChecked()
        assert not widget.message_viewer.match_req_resp_checkbox.isChecked()
        assert widget.message_viewer.decode_checkbox.isChecked()

        widget.message_viewer.outgoing_checkbox.setChecked(True)
        widget.message_viewer.outgoing_checkbox_clicked()
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() > 0)

        assert not widget.message_viewer.incoming_checkbox.isChecked()
        assert widget.message_viewer.outgoing_checkbox.isChecked()
        assert not widget.message_viewer.match_req_resp_checkbox.isChecked()
        assert widget.message_viewer.decode_checkbox.isChecked()

    def test_message_browse_exclusive_checkboxes(self, qtbot, server_good_logon, widget, main_window, context):
        TestNetworkMessageViewer.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: not widget.connect_button.isEnabled())
        widget.skip_network_timer = True
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, '{"name": "amltIHNtaXRo"}')

        qtbot.mouseClick(widget.messages_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() > 0)

        assert not widget.message_viewer.incoming_checkbox.isChecked()
        assert not widget.message_viewer.outgoing_checkbox.isChecked()
        assert not widget.message_viewer.match_req_resp_checkbox.isChecked()
        assert widget.message_viewer.decode_checkbox.isChecked()

        sleep(1)
        widget.message_viewer.incoming_checkbox.setChecked(True)
        widget.message_viewer.incoming_checkbox_clicked()
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() == 2)

        assert widget.message_viewer.incoming_checkbox.isChecked()
        assert not widget.message_viewer.outgoing_checkbox.isChecked()
        assert not widget.message_viewer.match_req_resp_checkbox.isChecked()
        assert widget.message_viewer.decode_checkbox.isChecked()

        widget.message_viewer.outgoing_checkbox.setChecked(True)
        widget.message_viewer.outgoing_checkbox_clicked()
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() > 0)

        assert not widget.message_viewer.incoming_checkbox.isChecked()
        assert widget.message_viewer.outgoing_checkbox.isChecked()
        assert not widget.message_viewer.match_req_resp_checkbox.isChecked()
        assert widget.message_viewer.decode_checkbox.isChecked()

    def test_message_browse_req_resp_matching(self, qtbot, server_good_logon, widget, main_window, context):
        TestNetworkMessageViewer.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: not widget.connect_button.isEnabled())
        widget.skip_network_timer = True
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, '{"requestId": "1234", "name": "Jose"}')
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, '{"name": "amltIHNtaXRo"}')
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, '{"name": "amltIHNtaXRo"}')
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, '{"name": "amltIHNtaXRo"}')
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, '{"requestId": "567", "name": "Jose"}')

        sleep(1)
        qtbot.mouseClick(widget.messages_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() > 0)
        assert not widget.message_viewer.incoming_checkbox.isChecked()
        assert not widget.message_viewer.outgoing_checkbox.isChecked()
        assert not widget.message_viewer.match_req_resp_checkbox.isChecked()
        assert widget.message_viewer.decode_checkbox.isChecked()

        TestNetworkMessageViewer.verify_listbox(widget.message_viewer.message_list,
                                              [" <-  LOGON",
                                               " ->  LOGON",
                                               " <-  GET_AVAILABLE_SERVICES",
                                               " <-  GET_SYSTEM_STATUS",
                                               " ->  [Action Missing]",
                                               " ->  [Action Missing]",
                                               " ->  [Action Missing]",
                                               " ->  [Action Missing]",
                                               " ->  [Action Missing]"],
                                              starts_with=True)

        widget.message_viewer.match_req_resp_checkbox.setChecked(True)
        widget.message_viewer.match_checkbox_clicked()

        qtbot.waitUntil(lambda: widget.message_viewer.match_req_resp_checkbox.isChecked())

        TestNetworkMessageViewer.verify_listbox(widget.message_viewer.message_list,
                                              [" ->  [Action Missing]",
                                               " ->  [Action Missing]",
                                               " <-  GET_SYSTEM_STATUS",
                                               " <-  GET_AVAILABLE_SERVICES",
                                               " ->  LOGON",
                                               " <-  LOGON",
                                               " ->  [Action Missing]",
                                               " ->  [Action Missing]",
                                               " ->  [Action Missing]"],
                                              starts_with=True)

        widget.message_viewer.match_req_resp_checkbox.setChecked(False)
        widget.message_viewer.match_checkbox_clicked()
        qtbot.waitUntil(lambda: not widget.message_viewer.match_req_resp_checkbox.isChecked())

        TestNetworkMessageViewer.verify_listbox(widget.message_viewer.message_list,
                                              [" <-  LOGON",
                                               " ->  LOGON",
                                               " <-  GET_AVAILABLE_SERVICES",
                                               " <-  GET_SYSTEM_STATUS",
                                               " ->  [Action Missing]",
                                               " ->  [Action Missing]",
                                               " ->  [Action Missing]",
                                               " ->  [Action Missing]",
                                               " ->  [Action Missing]"],
                                              starts_with=True)

    def test_message_browse_search_find_in_base64_encoded_field(self, qtbot, server_good_logon, widget, main_window, context):
        TestNetworkMessageViewer.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: not widget.connect_button.isEnabled())
        widget.skip_network_timer = True
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, PLUGINS_RESPONSE)
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, ACCESS_FORM_ACCEPTED)
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, ENCODED_PAYLOAD_RESPONSE)

        qtbot.mouseClick(widget.messages_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() > 0)

        sleep(1)
        qtbot.mouseClick(widget.message_viewer.search_text, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.keyClicks(widget.message_viewer.search_text, "SysOp")
        qtbot.keyClick(widget.message_viewer.search_text, Qt.Qt.Key_Return)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() == 1)

    def test_message_browse_search_nothing_found(self, qtbot, server_good_logon, widget, main_window, context):
        TestNetworkMessageViewer.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: not widget.connect_button.isEnabled())
        widget.skip_network_timer = True
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, PLUGINS_RESPONSE)
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, ACCESS_FORM_ACCEPTED)
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, ENCODED_PAYLOAD_RESPONSE)

        qtbot.mouseClick(widget.messages_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() > 0)

        qtbot.mouseClick(widget.message_viewer.search_text, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.keyClicks(widget.message_viewer.search_text, "FoShiZZle")
        qtbot.keyClick(widget.message_viewer.search_text, Qt.Qt.Key_Return)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() == 0)

    def test_message_browse_search_finds_in_key(self, qtbot, server_good_logon, widget, main_window, context):
        TestNetworkMessageViewer.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: not widget.connect_button.isEnabled())
        widget.skip_network_timer = True
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, PLUGINS_RESPONSE)
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, ACCESS_FORM_ACCEPTED)
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, ENCODED_PAYLOAD_RESPONSE)

        qtbot.mouseClick(widget.messages_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() > 0)

        qtbot.mouseClick(widget.message_viewer.search_text, qt_api.QtCore.Qt.MouseButton.LeftButton)
        sleep(1)
        qtbot.keyClicks(widget.message_viewer.search_text, "responseCode")
        qtbot.keyClick(widget.message_viewer.search_text, Qt.Qt.Key_Return)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() == 3)

    def test_message_browse_search_finds_in_value(self, qtbot, server_good_logon, widget, main_window, context):
        TestNetworkMessageViewer.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: not widget.connect_button.isEnabled())
        widget.skip_network_timer = True
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, PLUGINS_RESPONSE)
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, ACCESS_FORM_ACCEPTED)
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, ENCODED_PAYLOAD_RESPONSE)

        qtbot.mouseClick(widget.messages_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() > 0)

        qtbot.mouseClick(widget.message_viewer.search_text, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.keyClicks(widget.message_viewer.search_text, "Super Chat")
        qtbot.keyClick(widget.message_viewer.search_text, Qt.Qt.Key_Return)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() == 1)

    def test_message_browse_search_finds_using_regex(self, qtbot, server_good_logon, widget, main_window, context):
        TestNetworkMessageViewer.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: not widget.connect_button.isEnabled())
        widget.skip_network_timer = True
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, PLUGINS_RESPONSE)
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, ACCESS_FORM_ACCEPTED)
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, ENCODED_PAYLOAD_RESPONSE)

        qtbot.mouseClick(widget.messages_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() > 0)

        qtbot.mouseClick(widget.message_viewer.search_text, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.keyClicks(widget.message_viewer.search_text, "[Ss]uper [cC]h")
        qtbot.keyClick(widget.message_viewer.search_text, Qt.Qt.Key_Return)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() == 1)

    def test_message_browse_search_finds_using_invalid_regex(self, qtbot, server_good_logon, widget, main_window, context):
        TestNetworkMessageViewer.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: not widget.connect_button.isEnabled())
        widget.skip_network_timer = True
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, PLUGINS_RESPONSE)
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, ACCESS_FORM_ACCEPTED)
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, ENCODED_PAYLOAD_RESPONSE)

        qtbot.mouseClick(widget.messages_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() > 0)

        qtbot.mouseClick(widget.message_viewer.search_text, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.keyClicks(widget.message_viewer.search_text, "[Ssuper [cCh")
        qtbot.keyClick(widget.message_viewer.search_text, Qt.Qt.Key_Return)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() == 0)

    def test_message_browse_search_finds_using_invalid_regex_then_clear_search(self, qtbot, server_good_logon, widget,
                                                                               main_window, context):
        TestNetworkMessageViewer.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: not widget.connect_button.isEnabled())
        widget.skip_network_timer = True
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, PLUGINS_RESPONSE)
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, ACCESS_FORM_ACCEPTED)
        TestNetworkMessageViewer.send_to_client_and_wait(qtbot, server_good_logon, context, ENCODED_PAYLOAD_RESPONSE)

        qtbot.mouseClick(widget.messages_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() > 0)

        qtbot.mouseClick(widget.message_viewer.search_text, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.keyClicks(widget.message_viewer.search_text, "[Ssuper [cCh")
        qtbot.keyClick(widget.message_viewer.search_text, Qt.Qt.Key_Return)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() == 0)

        widget.message_viewer.search_text.clear()
        qtbot.keyClick(widget.message_viewer.search_text, Qt.Qt.Key_Return)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() >= 5)
