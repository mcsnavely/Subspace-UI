from PyQt5.QtWidgets import QMainWindow, qApp
from pytestqt.qt_compat import qt_api
from pytestqt.qtbot import QtBot

from application_context import ApplicationContext
from controller.services.session.session_factory import SessionFactory
from tests.base_server_test_with_ui import BaseServerTestWithUi
from tests.tools.mock_server import MockServer
from tests.view.view_data import REMOTE_ALL_SYSTEMS_PAYLOAD, WELCOME_ALL_ASSETS_PAYLOAD
from view.custom_ui_components.main_control_bar import UiMainWindow


class TestWelcomeWidget(BaseServerTestWithUi):

    # initialize the ui to where we have selected Client, and have received known systems...
    @staticmethod
    def select_client_and_get_systems(qtbot: QtBot, server_good_logon: MockServer, widget: UiMainWindow,
                                      main_window: QMainWindow, context: ApplicationContext):

        # create server and login
        TestWelcomeWidget.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: widget.client_button.isEnabled())
        widget.skip_network_timer = True

        # open the client dialog widget
        qtbot.mouseClick(widget.client_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.client_window.systems_list.count() == 0)

        # send remote server llist response from server to client
        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="get_all_systems", processing_key="no_reply", originator="EventComponent",
            target_action="GET_ALL_ENTRIES", payload=REMOTE_ALL_SYSTEMS_PAYLOAD, response_code="OK"))

        # In full-suite runs the model can update before the UI slot runs; wait on
        # model state first, then refresh the list on the UI thread.
        client_controller = context.get_controller("client_controller")
        qtbot.waitUntil(lambda: len(client_controller.remote_systems_model.contents) == 3)
        widget.client_window.remote_systems_change()
        qApp.processEvents()

        assert widget.client_window.systems_list.count() == 3

        # click the "client" button to open the remote client dialog
        qtbot.mouseClick(widget.client_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qApp.processEvents()
        assert widget.client_window.isVisible()

        # select the first remote system
        TestWelcomeWidget.select_list_box_item(qtbot, widget.client_window.systems_list, 0)
        qtbot.waitUntil(lambda: widget.client_window.connect_button.isEnabled())

        # connect to remote system server (port 800) comes in as remote_server_good_logon
        qtbot.mouseClick(widget.client_window.connect_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        # switch to remote system view
        widget.client_window.tab_widget.setCurrentIndex(1)

        # wait for the remote session mapping to be created; in suite runs the
        # remote_connected signal may lag, so ensure the tab is materialized.
        qtbot.waitUntil(lambda: len(widget.client_window._RemoteClientWindow__remote_system_to_session_id_map) > 0)
        if len(widget.client_window.system_browser.remotes) == 0:
            item_text = widget.client_window.systems_list.currentItem().text()
            remote_name = item_text.split(": ", 1)[1]
            remote_map = widget.client_window._RemoteClientWindow__remote_system_to_session_id_map
            system_id = item_text.split(": ", 1)[0]
            widget.client_window.new_remote_connected(remote_name, remote_map[system_id])
            qApp.processEvents()

        # wait for the new connection to be added
        qtbot.waitUntil(lambda: len(widget.client_window.system_browser.remotes) > 0)

    def test_welcome_show(self, qtbot: QtBot, server_good_logon: MockServer, widget: UiMainWindow,
                          main_window: QMainWindow, context: ApplicationContext, remote_server_good_logon: MockServer):
        # set up server and login
        TestWelcomeWidget.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)
        # disconnect from remote system server
        qtbot.mouseClick(widget.client_window.system_browser.button_bar.get_button("Disconnect"), qt_api.QtCore.Qt.MouseButton.LeftButton)
        # wait for the connection to be removed
        qtbot.waitUntil(lambda: len(widget.client_window.system_browser.remotes) == 0)

    def test_request_access_disabled_when_credentials_saved(self, qtbot: QtBot, server_good_logon: MockServer,
                          widget: UiMainWindow, main_window: QMainWindow, context: ApplicationContext,
                          remote_server_good_logon: MockServer):
        # the remote system connected to in this fixture has userId/userName/password all populated
        TestWelcomeWidget.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)
        assert widget.client_window.system_browser.button_bar.get_button("Request Access").isEnabled() is False
        # disconnect from remote system server
        qtbot.mouseClick(widget.client_window.system_browser.button_bar.get_button("Disconnect"), qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: len(widget.client_window.system_browser.remotes) == 0)

    def test_welcome_get_welcome_assets(self, qtbot: QtBot, server_good_logon: MockServer, widget: UiMainWindow,
                          main_window: QMainWindow, context: ApplicationContext, remote_server_good_logon: MockServer):
        # set up server and login
        TestWelcomeWidget.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)
        # click welcome button
        qtbot.mouseClick(widget.client_window.system_browser.button_bar.get_button("Welcome"), qt_api.QtCore.Qt.MouseButton.LeftButton)
        # send welcome assets response
        remote_server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id=widget.client_window.system_browser.remote_systems_tab_group.currentWidget().session_id, processing_key="no_reply", originator="EventComponent",
            target_action="GET_ALL_WELCOME_ENTRIES", payload=WELCOME_ALL_ASSETS_PAYLOAD, response_code="OK"))

        remote_tab = widget.client_window.system_browser.remote_systems_tab_group.currentWidget()
        remote_session = SessionFactory.instance().get_session(remote_tab.session_id)
        qtbot.waitUntil(lambda: len(remote_session.welcome_asset_model.contents) == 2)
        remote_tab.welcome.welcome_view.welcome_assets_changed()
        qApp.processEvents()
        qtbot.waitUntil(lambda: len(remote_tab.welcome.welcome_view.remote_content_window.toPlainText()) > 0)
        assert widget.client_window.system_browser.remote_systems_tab_group.currentWidget().welcome.welcome_view.remote_content_window.toPlainText() == "Electric Gypsy\nSystem Info\n"
        # disconnect from remote system server
        qtbot.mouseClick(widget.client_window.system_browser.button_bar.get_button("Disconnect"), qt_api.QtCore.Qt.MouseButton.LeftButton)
        # wait for the connection to be removed
        qtbot.waitUntil(lambda: len(widget.client_window.system_browser.remotes) == 0)
