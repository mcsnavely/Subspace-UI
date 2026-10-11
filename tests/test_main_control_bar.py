from io import StringIO
import json

from PyQt5 import QtGui, QtWidgets
from pytestqt.qt_compat import qt_api

from SubSpace_Gui_Main import QtLogStream
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from tests.base_server_test_with_ui import BaseServerTestWithUi
from tests.view.view_data import NOTIFICATION_EVENT
from view.custom_ui_components.custom_ui_controls.button_bar import ButtonBar


class TestMainControlBar(BaseServerTestWithUi):

    def test_client_notification_button_stays_yellow_for_unread_notifications(self):
        button_bar = ButtonBar(True, "Welcome", "Notifications")
        notifications_button = button_bar.get_button("Notifications")

        button_bar.highlight_button("Welcome")
        button_bar.set_notification_unread(True)
        assert "color : yellow" in notifications_button.styleSheet()
        assert "background-color : yellow" not in notifications_button.styleSheet()
        assert "background-color : gray" in notifications_button.styleSheet()

        button_bar.highlight_button("Notifications")
        assert "color : yellow" in notifications_button.styleSheet()
        assert "background-color : darkblue" in notifications_button.styleSheet()

        button_bar.set_notification_unread(False)
        assert "darkblue" in notifications_button.styleSheet()
        assert "color : yellow" not in notifications_button.styleSheet()

    def test_compact_controls_and_application_log(self, qtbot, widget, main_window):
        main_layout = widget.centralwidget.layout()
        button_layout = main_layout.itemAt(0).layout()

        assert main_window.width() == 900
        assert button_layout.spacing() == 4
        assert button_layout.alignment() & qt_api.QtCore.Qt.AlignTop
        assert main_layout.itemAt(1).layout().itemAt(2).widget() is widget.application_log
        assert main_layout.itemAt(2).widget() is widget.rocket_illustration

        terminal_output = StringIO()
        stream = QtLogStream(terminal_output)
        stream.text_written.connect(widget.append_log_text)
        stream.write("connected\n")

        assert terminal_output.getvalue() == "connected\n"
        assert widget.application_log.toPlainText() == "connected\n"

        for line in range(1001):
            widget.append_log_text(f"line {line}\n")

        log_lines = widget.application_log.toPlainText().splitlines()
        assert widget.application_log.document().blockCount() <= 1000
        assert log_lines[0] == "line 2"
        assert log_lines[-1] == "line 1000"

        qtbot.mouseClick(widget.log_toggle_button, qt_api.QtCore.Qt.LeftButton)
        assert widget.application_log.isHidden()
        assert widget.log_toggle_button.arrowType() == qt_api.QtCore.Qt.RightArrow
        qtbot.mouseClick(widget.log_toggle_button, qt_api.QtCore.Qt.LeftButton)
        assert not widget.application_log.isHidden()

    def test_system_status_displayed_after_connection(self, qtbot, server_good_logon, widget, main_window, context):
        assert not widget.system_status_panel.isVisible()
        TestMainControlBar.connect_and_login(qtbot, main_window, widget, context)

        matcher = MessageMatcherBuilder(False).having("targetAction", "GET_SYSTEM_STATUS").build()
        qtbot.waitUntil(lambda: len(server_good_logon.get_received_messages(matcher=matcher)) == 1)
        request = json.loads(server_good_logon.get_received_messages(matcher=matcher)[0])
        assert request["requestId"] == "system_status"
        assert request["targetKey"] == "AdminComponent"
        assert request["targetAction"] == "GET_SYSTEM_STATUS"
        assert request["payload"] == ""
        assert widget.system_status_refresh_timer.interval() == 15_000
        assert widget.system_status_refresh_timer.isActive()

        widget.system_status_refresh_timer.timeout.emit()
        qtbot.waitUntil(lambda: len(server_good_logon.get_received_messages(matcher=matcher)) == 2)

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="system_status", processing_key="no_reply", originator="AdminComponent",
            target_action="GET_SYSTEM_STATUS",
            payload=json.dumps({"connectedUsers": 3, "loggedInUsers": 1, "notLoggedInUsers": 2}),
            response_code="OK"))

        qtbot.waitUntil(lambda: widget.system_status_panel.isVisible())
        assert widget.connected_users_value.text() == "3"
        assert widget.logged_in_users_value.text() == "1"
        assert widget.not_logged_in_users_value.text() == "2"

        context.get_controller("main_controller").network_status_model.connected = False
        qtbot.waitUntil(lambda: not widget.system_status_refresh_timer.isActive())
        assert not widget.system_status_panel.isVisible()

    def test_logon(self, qtbot, server_good_logon, widget, main_window, context):
        assert not widget.shutdown_button.isEnabled()
        assert not widget.admin_button.isEnabled()
        assert not widget.notification_button.isEnabled()
        assert widget.connect_button.isEnabled()
        TestMainControlBar.connect_and_login(qtbot, main_window, widget, context)

        assert widget.shutdown_button.isEnabled()
        assert widget.admin_button.isEnabled()
        assert widget.notification_button.isEnabled()
        assert not widget.connect_button.isEnabled()

    def test_logon_and_shutdown(self, qtbot, server_good_logon, widget, main_window, context, monkeypatch):
        quit_calls = []
        # A real quit() sets Qt's quitNow flag, after which every later QEventLoop.exec() returns immediately and
        # qtbot waits in subsequent tests stop processing events.
        monkeypatch.setattr(QtWidgets.qApp, "quit", lambda: quit_calls.append(True))
        TestMainControlBar.connect_and_login(qtbot, main_window, widget, context)
        qtbot.mouseClick(widget.shutdown_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        assert quit_calls == [True]

    def test_events_notification_indicator(self, qtbot, server_good_logon, widget, main_window, context):
        TestMainControlBar.connect_and_login(qtbot, main_window, widget, context)
        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="EventDispatchComponent10", processing_key="no_reply", originator="EventComponent",
            target_action="send", payload=NOTIFICATION_EVENT, response_code="OK"))
        qtbot.waitUntil(
            lambda: widget.notification_button.palette().color(QtGui.QPalette.ButtonText).name() == "#ffff00")
