from io import StringIO

from PyQt5 import QtGui
from pytestqt.qt_compat import qt_api

from SubSpace_Gui_Main import QtLogStream
from tests.base_server_test_with_ui import BaseServerTestWithUi
from tests.view.view_data import NOTIFICATION_EVENT


class TestMainControlBar(BaseServerTestWithUi):

    def test_compact_controls_and_application_log(self, qtbot, widget, main_window):
        main_layout = widget.centralwidget.layout()
        button_layout = main_layout.itemAt(0).layout()

        assert main_window.width() == 900
        assert button_layout.spacing() == 4
        assert button_layout.alignment() & qt_api.QtCore.Qt.AlignTop
        assert main_layout.itemAt(1).widget() is widget.application_log
        assert main_layout.itemAt(2).widget() is widget.rocket_illustration

        terminal_output = StringIO()
        stream = QtLogStream(terminal_output)
        stream.text_written.connect(widget.append_log_text)
        stream.write("connected\n")

        assert terminal_output.getvalue() == "connected\n"
        assert widget.application_log.toPlainText() == "connected\n"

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

    def test_logon_and_shutdown(self, qtbot, server_good_logon, widget, main_window, context):
        TestMainControlBar.connect_and_login(qtbot, main_window, widget, context)
        qtbot.mouseClick(widget.shutdown_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

    def test_events_notification_indicator(self, qtbot, server_good_logon, widget, main_window, context):
        TestMainControlBar.connect_and_login(qtbot, main_window, widget, context)
        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="EventDispatchComponent10", processing_key="no_reply", originator="EventComponent",
            target_action="send", payload=NOTIFICATION_EVENT, response_code="OK"))
        qtbot.waitUntil(
            lambda: widget.notification_button.palette().color(QtGui.QPalette.ButtonText).name() == "#ffff00")
