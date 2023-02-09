from PyQt5 import QtGui
from pytestqt import qtbot
from pytestqt.qt_compat import qt_api

from tests.base_server_test_with_ui import BaseServerTestWithUi
from tests.view.view_data import ACCESS_FORM_RESPONSE, NOTIFICATION_EVENT, USERS_RESPONSE, NOTIFICATION_EVENT_3, \
    NOTIFICATION_EVENT_2
from tools.network_message_container import MessageContainer
from view.custom_ui_components.network_message_viewer import NetworkMessageViewer

YELLOW = "#ffff00"


class TestNetworkMessageViewer(BaseServerTestWithUi):

    def test_message_browse(self, qtbot, server_good_logon, widget, main_window, context):
        TestNetworkMessageViewer.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: not widget.connect_button.isEnabled())
        widget.skip_network_timer = True

        qtbot.mouseClick(widget.messages_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() > 0)

        assert widget.message_viewer.message_list.count() == 2

    def test_message_browse_refresh(self, qtbot, server_good_logon, widget, main_window, context):
        TestNetworkMessageViewer.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: not widget.connect_button.isEnabled())
        widget.skip_network_timer = True

        qtbot.mouseClick(widget.messages_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() == 2)

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="EventDispatchComponent10", processing_key="no_reply", originator="EventDispatchComponent",
            target_action="send", payload=NOTIFICATION_EVENT_2, response_code=0))
        qtbot.waitUntil(lambda: widget.notification_button.palette().color(QtGui.QPalette.ButtonText).name() == YELLOW)

        qtbot.mouseClick(widget.message_viewer.refresh_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() == 3)

    def test_message_browse_raw_view(self, qtbot, server_good_logon, widget, main_window, context):
        TestNetworkMessageViewer.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: not widget.connect_button.isEnabled())
        widget.skip_network_timer = True

        qtbot.mouseClick(widget.messages_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.message_viewer.message_list.count() == 2)

        TestNetworkMessageViewer.select_list_box_item(qtbot, widget.message_viewer.message_list, 0)
        qtbot.waitUntil(lambda: len(widget.message_viewer.tab_widget.currentWidget().text_area.toPlainText()) > 0)

        TestNetworkMessageViewer.select_list_box_item(qtbot, widget.message_viewer.message_list, 1)
        qtbot.waitUntil(lambda: len(widget.message_viewer.tab_widget.currentWidget().text_area.toPlainText()) > 0)
