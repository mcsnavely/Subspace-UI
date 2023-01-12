from time import sleep

from PyQt5 import QtGui
from PyQt5.QtWidgets import qApp
from pytestqt.qt_compat import qt_api

from tests.BaseServerTestWithUi import BaseServerTestWithUi
from tests.view.view_data import NOTIFICATION_EVENT


class TestMainControlBar(BaseServerTestWithUi):

    @staticmethod
    def connect_and_login(qtbot, main_window, widget, context):
        qtbot.addWidget(main_window)
        main_window.show()
        qtbot.mouseClick(widget.connect_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitSignal(
            context.get_controller("main_controller").network_status_model.network_status_model_changed)
        qApp.processEvents()

    def test_logon(self, qtbot, server_good_logon, widget, main_window, context):
        TestMainControlBar.connect_and_login(qtbot, main_window, widget, context)
        assert widget.statusbar.currentMessage() == "Phase: connected"

    def test_logon_and_shutdown(self, qtbot, server_good_logon, widget, main_window, context):
        TestMainControlBar.connect_and_login(qtbot, main_window, widget, context)
        assert widget.statusbar.currentMessage() == "Phase: connected"
        qtbot.mouseClick(widget.shutdown_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        assert widget.statusbar.currentMessage() == "Phase: not connected"

    def test_events_notification_indicator(self, qtbot, server_good_logon, widget, main_window, context):
        TestMainControlBar.connect_and_login(qtbot, main_window, widget, context)
        assert widget.statusbar.currentMessage() == "Phase: connected"

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="EventDispatchComponent10", processing_key="no_reply", originator="EventDispatchComponent",
            target_action="send", payload=NOTIFICATION_EVENT, response_code=0))

        qtbot.waitForWindowShown(main_window)
        qApp.processEvents()
        sleep(1)

        assert widget.notification_button.palette().color(QtGui.QPalette.ButtonText).name() == "#ffff00"    # yellow

