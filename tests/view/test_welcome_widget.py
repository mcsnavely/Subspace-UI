# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import pytest

from PyQt6.QtWidgets import QApplication, QMainWindow
from pytestqt.qt_compat import qt_api
from pytestqt.qtbot import QtBot

from application_context import ApplicationContext
from controller.services.session.session_factory import SessionFactory
from tests.base_server_test_with_ui import BaseServerTestWithUi
from tests.tools.mock_server import MockServer
from tests.view.view_data import CLIENT_SERVICES_PAYLOAD, REMOTE_ALL_SYSTEMS_PAYLOAD, WELCOME_ALL_ASSETS_PAYLOAD
from view.custom_ui_components.main_control_bar import UiMainWindow
from view.custom_ui_components.welcome.welcome_widget import WelcomeWidget


class TestWelcomeWidget(BaseServerTestWithUi):

    @pytest.fixture()
    def available_services_payload(self):
        return CLIENT_SERVICES_PAYLOAD

    def test_welcome_scroll_position_survives_reload_and_resets_on_connection(
            self, qtbot, context, monkeypatch):
        session = context.get_local_session()
        controller = context.get_controller("welcome_controller")
        monkeypatch.setattr(controller, "get_all_welcome_assets", lambda *_: None)
        welcome = WelcomeWidget(session.id, controller, None)
        qtbot.addWidget(welcome)
        welcome.resize(500, 300)
        welcome.show()
        content = "<p>Welcome line</p>" * 100
        welcome.remote_content_window.setHtml(content)
        scrollbar = welcome.remote_content_window.verticalScrollBar()
        qtbot.waitUntil(lambda: scrollbar.maximum() > 0)
        scrollbar.setValue(scrollbar.maximum() // 2)
        saved_position = scrollbar.value()

        welcome.show_prepared((content, {}))
        qtbot.waitUntil(lambda: scrollbar.value() == min(saved_position, scrollbar.maximum()))
        assert scrollbar.value() > 0

        session.remote_system_connected.emit()
        assert scrollbar.value() == 0
        welcome.show_prepared((content, {}))
        qtbot.waitUntil(lambda: scrollbar.value() == 0)

    # initialize the ui to where we have selected Client, and have received known systems...
    @staticmethod
    def select_client_and_get_systems(qtbot: QtBot, server_good_logon: MockServer, widget: UiMainWindow,
                                      main_window: QMainWindow, context: ApplicationContext,
                                      remote_server_good_logon: MockServer):

        # create server and login
        TestWelcomeWidget.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: widget.centralwidget.isEnabled())
        widget.skip_network_timer = True

        # open the client dialog widget
        widget.client_on_click()
        qtbot.waitUntil(lambda: widget.client_window.systems_list.count() == 0)

        # send remote server llist response from server to client
        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="get_all_systems", processing_key="no_reply", originator="EventComponent",
            target_action="GET_ALL_ENTRIES",
            payload=REMOTE_ALL_SYSTEMS_PAYLOAD.replace(
                "127.0.0.1:800", f"127.0.0.1:{remote_server_good_logon.port}"), response_code="OK"))

        # In full-suite runs the model can update before the UI slot runs; wait on
        # model state first, then refresh the list on the UI thread.
        client_controller = context.get_controller("client_controller")
        qtbot.waitUntil(lambda: len(client_controller.remote_systems_model.contents) == 3)
        widget.client_window.remote_systems_change()
        QApplication.processEvents()

        assert widget.client_window.systems_list.count() == 3

        # click the "client" button to open the remote client dialog
        widget.client_on_click()
        QApplication.processEvents()
        assert widget.client_window.isVisible()

        # select the first remote system
        TestWelcomeWidget.select_list_box_item(qtbot, widget.client_window.systems_list, 0)
        qtbot.waitUntil(lambda: widget.client_window.connect_button.isEnabled())

        # Connect to the isolated remote mock server.
        qtbot.mouseClick(widget.client_window.connect_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        # wait for the new connection to be added
        qtbot.waitUntil(lambda: len(widget.client_window.system_browser.remotes) == 2)

        remote_tab = widget.client_window.system_browser.remote_systems_tab_group.currentWidget()
        assert widget.client_window.tab_widget.currentWidget() is widget.client_window.system_browser
        assert remote_tab.button_bar_selected_name == "Welcome"
        assert remote_tab.welcome.isVisible()
        assert remote_tab.connection_status_banner.isVisible()
        assert remote_tab.connection_status_banner.connection_duration_label.text() == "00:00:00"

    def test_welcome_show(self, qtbot: QtBot, server_good_logon: MockServer, widget: UiMainWindow,
                          main_window: QMainWindow, context: ApplicationContext, remote_server_good_logon: MockServer):
        # set up server and login
        TestWelcomeWidget.select_client_and_get_systems(
            qtbot, server_good_logon, widget, main_window, context, remote_server_good_logon)
        remote_tab = widget.client_window.system_browser.remote_systems_tab_group.currentWidget()
        # disconnect from remote system server
        qtbot.mouseClick(widget.client_window.system_browser.button_bar.get_button("Disconnect"), qt_api.QtCore.Qt.MouseButton.LeftButton)
        # wait for the connection to be removed
        qtbot.waitUntil(lambda: len(widget.client_window.system_browser.remotes) == 1)
        assert widget.client_window.system_browser.remote_systems_tab_group.count() == 1
        assert widget.client_window.system_browser.remote_systems_tab_group.tabText(0) == "Administrator: "
        assert not remote_tab.connection_status_banner.isVisible()

    def test_request_access_disabled_when_credentials_saved(self, qtbot: QtBot, server_good_logon: MockServer,
                          widget: UiMainWindow, main_window: QMainWindow, context: ApplicationContext,
                          remote_server_good_logon: MockServer):
        # the remote system connected to in this fixture has userId/userName/password all populated
        TestWelcomeWidget.select_client_and_get_systems(
            qtbot, server_good_logon, widget, main_window, context, remote_server_good_logon)
        assert widget.client_window.system_browser.button_bar.get_button("Request Access").isEnabled() is False
        # disconnect from remote system server
        qtbot.mouseClick(widget.client_window.system_browser.button_bar.get_button("Disconnect"), qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: len(widget.client_window.system_browser.remotes) == 1)

    def test_sidebar_request_access_follows_credentials_and_acceptance(
            self, qtbot, server_good_logon, widget, main_window, context, remote_server_good_logon):
        self.select_client_and_get_systems(
            qtbot, server_good_logon, widget, main_window, context, remote_server_good_logon)
        client = widget.client_window
        browser = client.system_browser
        remote = browser.remote_systems_tab_group.currentWidget()
        session = SessionFactory.instance().get_session(remote.session_id)
        item = client.navigation_list.findItems("Request Access", qt_api.QtCore.Qt.MatchFlag.MatchExactly)[0]

        assert remote.has_credentials
        assert item.isHidden()

        remote.remote_system.password = ""
        browser.tab_changed()
        assert not remote.has_credentials
        qtbot.waitUntil(lambda: not item.isHidden())

        session.registration_form_model.is_accepted = True
        qtbot.waitUntil(item.isHidden)

    def test_administrator_and_remote_controls_and_sessions_stay_separate(
            self, qtbot, server_good_logon, widget, main_window, context, remote_server_good_logon):
        self.select_client_and_get_systems(
            qtbot, server_good_logon, widget, main_window, context, remote_server_good_logon)
        browser = widget.client_window.system_browser
        tabs = browser.remote_systems_tab_group
        remote = tabs.currentWidget()
        administrator = tabs.widget(0)
        remote_session = SessionFactory.instance().get_session(remote.session_id)
        assert remote_session is not context.get_local_session()
        assert remote.messaging.session is remote_session
        assert administrator.messaging.session is context.get_local_session()

        # An unsaved/guest remote must still allow registration.
        remote.remote_system = None
        browser.tab_changed()
        assert browser.button_bar.get_button("Request Access").isEnabled()
        assert browser.button_bar.get_button("Disconnect").isEnabled()
        tabs.setCurrentWidget(administrator)
        assert not browser.button_bar.get_button("Request Access").isEnabled()
        assert not browser.button_bar.get_button("Disconnect").isEnabled()
        tabs.setCurrentWidget(remote)
        assert browser.button_bar.get_button("Request Access").isEnabled()
        assert browser.button_bar.get_button("Disconnect").isEnabled()
        qtbot.mouseClick(browser.button_bar.get_button("Disconnect"), qt_api.QtCore.Qt.MouseButton.LeftButton)
        assert tabs.count() == 1
        assert tabs.currentWidget() is administrator
        assert not browser.button_bar.get_button("Request Access").isEnabled()
        assert not browser.button_bar.get_button("Disconnect").isEnabled()
        assert SessionFactory.instance().get_session(remote.session_id) is None
        assert context.get_local_session().network_status_model.connected

    @pytest.mark.parametrize("state", ["active", "background", "other-content"])
    def test_submitted_access_request_stays_hidden_for_that_connection(
            self, qtbot, server_good_logon, widget, main_window, context, remote_server_good_logon, state):
        self.select_client_and_get_systems(
            qtbot, server_good_logon, widget, main_window, context, remote_server_good_logon)
        browser = widget.client_window.system_browser
        tabs = browser.remote_systems_tab_group
        remote = tabs.currentWidget()
        administrator = tabs.widget(0)
        session = SessionFactory.instance().get_session(remote.session_id)
        remote.remote_system = None
        browser.tab_changed()
        button = browser.button_bar.get_button("Request Access")
        qtbot.waitUntil(lambda: not button.isHidden())
        qtbot.mouseClick(button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        session.registration_form_model.contents = {"fields": []}
        session.registration_form_model.error_message = "Submission failed"
        session.registration_form_model.is_accepted = False
        assert not button.isHidden()
        assert remote.access_request.isVisible()
        assert remote.access_request.error_label.text() == "Submission failed"
        if state == "background":
            tabs.setCurrentWidget(administrator)
        elif state == "other-content":
            qtbot.mouseClick(browser.button_bar.get_button("Welcome"), qt_api.QtCore.Qt.MouseButton.LeftButton)
        session.registration_form_model.is_accepted = True
        tabs.setCurrentWidget(remote)
        qtbot.waitUntil(button.isHidden)
        assert remote.button_bar_selected_name == "Welcome"
        assert remote.welcome.isVisible()
        assert not remote.can_select_content("Request Access")
        remote.select_content("Request Access")
        assert remote.welcome.isVisible()
        session.available_services_model.contents = session.available_services_model.contents
        session.registration_form_model.is_accepted = False
        tabs.setCurrentWidget(administrator)
        tabs.setCurrentWidget(remote)
        assert button.isHidden()
        qtbot.mouseClick(browser.button_bar.get_button("Disconnect"), qt_api.QtCore.Qt.MouseButton.LeftButton)
        assert SessionFactory.instance().get_session(session.id) is None

    def test_welcome_get_welcome_assets(self, qtbot: QtBot, server_good_logon: MockServer, widget: UiMainWindow,
                          main_window: QMainWindow, context: ApplicationContext, remote_server_good_logon: MockServer):
        # set up server and login
        TestWelcomeWidget.select_client_and_get_systems(
            qtbot, server_good_logon, widget, main_window, context, remote_server_good_logon)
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
        QApplication.processEvents()
        qtbot.waitUntil(lambda: len(remote_tab.welcome.welcome_view.remote_content_window.toPlainText()) > 0)
        assert widget.client_window.system_browser.remote_systems_tab_group.currentWidget().welcome.welcome_view.remote_content_window.toPlainText() == "Electric Gypsy\nSystem Info\n"
        # disconnect from remote system server
        qtbot.mouseClick(widget.client_window.system_browser.button_bar.get_button("Disconnect"), qt_api.QtCore.Qt.MouseButton.LeftButton)
        # wait for the connection to be removed
        qtbot.waitUntil(lambda: len(widget.client_window.system_browser.remotes) == 1)
