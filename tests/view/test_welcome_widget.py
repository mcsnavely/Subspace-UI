from time import sleep

from PyQt5.QtWidgets import QMainWindow, qApp
from pytestqt.qt_compat import qt_api
from pytestqt.qtbot import QtBot

from application_context import ApplicationContext
from tests.base_server_test_with_ui import BaseServerTestWithUi
from tests.tools.mock_server import MockServer
from tests.view.view_data import REMOTE_ALL_SYSTEMS_PAYLOAD, WELCOME_ALL_ASSETS_PAYLOAD
from view.custom_ui_components.main_control_bar import UiMainWindow


class TestWelcomeWidget(BaseServerTestWithUi):

    # initialize the ui to where we have selected Client, and have received known systems...
    @staticmethod
    def select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context):
        TestWelcomeWidget.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: widget.client_button.isEnabled())
        widget.skip_network_timer = True

        qtbot.mouseClick(widget.client_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.client_window.systems_list.count() == 0)

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="get_all_systems", processing_key="no_reply", originator="EventDispatchComponent",
            target_action="GET_ALL_ENTRIES", payload=REMOTE_ALL_SYSTEMS_PAYLOAD, response_code=0))

        qtbot.waitUntil(lambda: widget.client_window.systems_list.count() > 0)
        assert widget.client_window.systems_list.count() > 0

    def test_welcome_show(self, qtbot: QtBot, server_good_logon: MockServer, widget: UiMainWindow,
                          main_window: QMainWindow, context: ApplicationContext, remote_server_good_logon: MockServer):
        # set up server and login
        TestWelcomeWidget.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)
        assert widget.client_window.systems_list.count() == 3

        # click the "client" button to open the remote client dialog
        qtbot.mouseClick(widget.client_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qApp.processEvents()
        assert widget.client_window.isVisible()

        # select the first remote system
        TestWelcomeWidget.select_list_box_item(qtbot, widget.client_window.systems_list, 0)
        qtbot.waitUntil(lambda: widget.client_window.connect_button.isEnabled())

        # connect to remote system server (port 800)
        qtbot.mouseClick(widget.client_window.connect_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        # switch to remote system view
        widget.client_window.tab_widget.setCurrentIndex(1)

        # wait for the new connection to be added
        qtbot.waitUntil(lambda: len(widget.client_window.system_browser.remotes) > 0)


    def test_welcome_get_welcome_assets(self, qtbot: QtBot, server_good_logon: MockServer, widget: UiMainWindow,
                          main_window: QMainWindow, context: ApplicationContext, remote_server_good_logon: MockServer):
        # set up server and login
        TestWelcomeWidget.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)
        assert widget.client_window.systems_list.count() == 3

        # click the "client" button to open the remote client dialog
        qtbot.mouseClick(widget.client_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qApp.processEvents()
        assert widget.client_window.isVisible()

        # select the first remote system
        TestWelcomeWidget.select_list_box_item(qtbot, widget.client_window.systems_list, 0)
        qtbot.waitUntil(lambda: widget.client_window.connect_button.isEnabled())

        # connect to remote system server (port 800)
        qtbot.mouseClick(widget.client_window.connect_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        # switch to remote system view
        widget.client_window.tab_widget.setCurrentIndex(1)

        # wait for the new connection to be added
        qtbot.waitUntil(lambda: len(widget.client_window.system_browser.remotes) > 0)

        # click welcome button
        qtbot.mouseClick(widget.client_window.system_browser.button_bar.get_button("Welcome"), qt_api.QtCore.Qt.MouseButton.LeftButton)

        # send welcome assets response
        remote_server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id=widget.client_window.system_browser.remote_systems_tab_group.currentWidget().session_id, processing_key="no_reply", originator="EventDispatchComponent",
            target_action="GET_ALL_WELCOME_ENTRIES", payload=WELCOME_ALL_ASSETS_PAYLOAD, response_code=0))
        qApp.processEvents()
#        sleep(2)

        qtbot.waitUntil(lambda: len(widget.client_window.system_browser.remote_systems_tab_group.currentWidget().welcome.welcome_view.remote_content_window.toPlainText()) > 0)

        assert widget.client_window.system_browser.remote_systems_tab_group.currentWidget().welcome.welcome_view.remote_content_window.toPlainText() == "testing"

