# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json

import pytest
from PyQt6.QtWidgets import QApplication
from pytestqt.qt_compat import qt_api

from controller.data_transfer_objects.system_properties import SystemProperties
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.services.session.remote_session import RemoteSession
from controller.services.session.session_factory import SessionFactory
from tests.base_server_test_with_ui import BaseServerTestWithUi
from tests.view.view_data import REMOTE_ALL_SYSTEMS_PAYLOAD, USER_SEARCH_SINGLE_RESPONSE, \
    USER_SEARCH_MULTIPLE_RESPONSE_WITH_DUPES, USER_SEARCH_RESPONSE_WITH_MATCH_SYSTEMS, USER_SEARCH_RESPONSE_WITH_TWIN_SYSTEMS, \
    AVAILABLE_SERVICES_PAYLOAD, CLIENT_SERVICES_PAYLOAD


class TestRemoteClientWidget(BaseServerTestWithUi):

    @pytest.fixture()
    def available_services_payload(self):
        return CLIENT_SERVICES_PAYLOAD

    def test_service_updates_hide_navigation_and_actions_only_in_client_window(
            self, qtbot, server_good_logon, widget, main_window, context):
        self.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)
        client = widget.client_window
        browser = client.system_browser
        remote = browser.remote_systems_tab_group.currentWidget()
        qtbot.mouseClick(browser.button_bar.get_button("Chat"), qt_api.QtCore.Qt.MouseButton.LeftButton)
        assert remote.chat.isVisible()
        assert remote.chat.new_room_button.isVisible()
        outside = widget.notif_window
        outside.compose_button.setEnabled(True)
        outside.compose_button.show()

        payload = {"availableServices": [
            {"componentName": "WelcomeComponent", "targetAction": "GET_ALL_WELCOME_ENTRIES"},
            {"componentName": "NotificationComponent", "targetAction": "GET_NOTIFICATIONS_FOR_USER"},
            {"componentName": "OtherComponent", "targetAction": "START_ROOM"},
        ]}
        server_good_logon.send_to_client(self.create_response_message(
            target_action="GET_AVAILABLE_SERVICES", payload=json.dumps(payload)))
        qtbot.waitUntil(lambda: browser.button_bar.get_button("Chat").isHidden())
        assert remote.chat.isHidden()
        assert remote.welcome.isVisible()
        assert remote.button_bar_selected_name == "Welcome"
        assert not browser.button_bar.get_button("Welcome").isHidden()
        assert not browser.button_bar.get_button("Notifications").isHidden()
        assert remote.chat.new_room_button.isHidden()
        assert remote.notifications.notifications_dash.compose_button.isHidden()
        assert outside.compose_button.property("serviceAvailable") is None
        assert not outside.compose_button.isHidden()
        assert client.add_system_button.isHidden()
        assert not client.tab_widget.isTabVisible(client.tab_widget.indexOf(client.search_tab))
        remote.chat.new_room_button.setEnabled(False)
        remote.chat.new_room_button.setEnabled(True)
        remote.chat.new_room_button.show()
        assert remote.chat.new_room_button.isHidden()
        remote.select_content("Chat")
        assert remote.welcome.isVisible()
        assert remote.chat.isHidden()

        server_good_logon.send_to_client(self.create_response_message(
            target_action="GET_AVAILABLE_SERVICES", payload='{"availableServices":[]}'))
        qtbot.waitUntil(lambda: browser.button_bar.get_button("Welcome").isHidden())
        assert remote.welcome.isHidden()
        assert remote.button_bar_selected_name is None

    def test_switching_servers_uses_each_sessions_service_list(
            self, qtbot, server_good_logon, remote_server_good_logon, widget, main_window, context):
        self.select_client_and_get_systems(
            qtbot, server_good_logon, widget, main_window, context, remote_server_good_logon.port)
        client = widget.client_window
        browser = client.system_browser
        tabs = browser.remote_systems_tab_group
        administrator = tabs.currentWidget()
        self.select_list_box_item(qtbot, client.systems_list, 0)
        qtbot.mouseClick(client.connect_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: tabs.count() == 2)
        remote = tabs.currentWidget()
        session = SessionFactory.instance().get_session(remote.session_id)
        qtbot.waitUntil(lambda: remote.can_select_content("Chat"))
        session.available_services_model.contents = {"availableServices": [
            {"componentName": "WelcomeComponent", "targetAction": "GET_ALL_WELCOME_ENTRIES"},
            {"componentName": "ChatComponent", "targetAction": "GET_CREATED_ROOMS"},
            {"componentName": "ChatComponent", "targetAction": "GET_JOINED_ROOMS"},
        ]}
        qtbot.waitUntil(remote.chat.new_room_button.isHidden)
        assert not browser.button_bar.get_button("Chat").isHidden()
        qtbot.mouseClick(browser.button_bar.get_button("Chat"), qt_api.QtCore.Qt.MouseButton.LeftButton)
        assert remote.chat.isVisible()
        assert remote.chat.new_room_button.isHidden()
        assert client.add_system_button.isVisible()
        tabs.setCurrentWidget(administrator)
        qtbot.mouseClick(browser.button_bar.get_button("Chat"), qt_api.QtCore.Qt.MouseButton.LeftButton)
        assert administrator.chat.new_room_button.isVisible()
        session.available_services_model.contents = {"availableServices": []}
        qtbot.waitUntil(lambda: not remote.can_select_content("Chat"))
        assert not browser.button_bar.get_button("Chat").isHidden()
        tabs.setCurrentWidget(remote)
        assert browser.button_bar.get_button("Chat").isHidden()
        tabs.setCurrentWidget(administrator)
        assert not browser.button_bar.get_button("Chat").isHidden()

    @staticmethod
    def wait_for_search_results(qtbot, widget, context, expected_count):
        client_controller = context.get_controller("client_controller")
        qtbot.waitUntil(lambda: widget.client_window.tab_widget.currentWidget().results_list.count() == expected_count
                        or len(client_controller.search_model.contents) > 0)
        widget.client_window.tab_widget.currentWidget().search_results_change()
        QApplication.processEvents()
        qtbot.waitUntil(lambda: widget.client_window.tab_widget.currentWidget().results_list.count() == expected_count)

    # initialize the ui to where we have selected Client, and have received known systems...
    def select_client_and_get_systems(self, qtbot, server_good_logon, widget, main_window, context,
                                      remote_port=None):
        TestRemoteClientWidget.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: widget.centralwidget.isEnabled())
        widget.skip_network_timer = True

        widget.client_on_click()
        qtbot.waitUntil(lambda: widget.client_window.systems_list.count() == 0)

        payload = REMOTE_ALL_SYSTEMS_PAYLOAD
        if remote_port is not None:
            payload = payload.replace("127.0.0.1:800", f"127.0.0.1:{remote_port}")
        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="get_all_systems", processing_key="no_reply", originator="EventComponent",
            target_action="GET_ALL_ENTRIES", payload=payload, response_code="OK"))

        # In full-suite runs the model can update before the UI slot runs; wait on
        # model state first, then refresh the list on the UI thread.
        client_controller = context.get_controller("client_controller")
        qtbot.waitUntil(lambda: len(client_controller.remote_systems_model.contents) == 3)
        widget.client_window.remote_systems_change()
        QApplication.processEvents()

        assert widget.client_window.systems_list.count() == 3

    def test_get_all_remote_systems(self, qtbot, server_good_logon, widget, main_window, context):
        self.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)
        assert widget.client_window.systems_list.count() == 3
        assert widget.client_window.tab_widget.currentWidget() is widget.client_window.system_browser

        assert widget.client_window.connect_button.isEnabled() is False
        assert widget.client_window.delete_system_button.isEnabled() is False
        assert widget.client_window.update_system_button.isEnabled() is False
        assert widget.client_window.add_system_button.isEnabled() is True

        TestRemoteClientWidget.select_list_box_item(qtbot, widget.client_window.systems_list, 2)

        assert widget.client_window.connect_button.isEnabled() is True
        assert widget.client_window.delete_system_button.isEnabled() is True
        assert widget.client_window.update_system_button.isEnabled() is True
        assert widget.client_window.add_system_button.isEnabled() is True

    def test_system_action_buttons_are_compact_and_aligned_below_wider_list(
            self, qtbot, server_good_logon, widget, main_window, context):
        self.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)
        client = widget.client_window
        qtbot.waitUntil(lambda: client.systems_list.width() > 140)

        assert client.systems_sidebar.maximumWidth() == 232
        assert client.systems_sidebar.width() == 232
        buttons = (client.connect_button, client.add_system_button,
                   client.delete_system_button, client.update_system_button)
        assert all(not button.icon().isNull() for button in buttons)
        assert tuple(button.toolTip() for button in buttons) == (
            "Connect", "Add System", "Delete System", "Edit System")
        assert tuple(button.accessibleName() for button in buttons) == (
            "Connect", "Add System", "Delete System", "Edit System")
        for button in buttons:
            button.show()
        QApplication.processEvents()
        assert len({button.y() for button in buttons}) == 1
        assert [button.x() for button in buttons] == sorted(button.x() for button in buttons)
        list_bottom = client.systems_list.mapTo(client.systems_sidebar, client.systems_list.rect().bottomLeft()).y()
        assert 0 <= buttons[0].geometry().top() - list_bottom <= 8
        assert buttons[-1].geometry().bottom() < client.navigation_list.geometry().top()
        assert all(button.width() == button.height() == 26 for button in buttons)

    def test_sidebar_lists_connections_and_drives_the_current_system(
            self, qtbot, server_good_logon, widget, main_window, context):
        self.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)
        client = widget.client_window
        assert client.connections_list.count() == 1
        assert client.connections_list.item(0).text().startswith("◆ Administrator")
        titles = [client.navigation_list.item(row).text() for row in range(client.navigation_list.count())]
        assert titles[:3] == ["Welcome", "Request Access", "Messaging"]
        assert titles[-1] == "User System Search"
        disconnect = client.navigation_list.findItems("Disconnect", qt_api.QtCore.Qt.MatchFlag.MatchExactly)[0]
        assert not disconnect.flags() & qt_api.QtCore.Qt.ItemFlag.ItemIsEnabled
        for row in range(client.navigation_list.count()):
            item = client.navigation_list.item(row)
            assert item.isHidden() == (not item.flags() & qt_api.QtCore.Qt.ItemFlag.ItemIsEnabled)
        assert disconnect.isHidden()
        welcome = client.navigation_list.findItems("Welcome", qt_api.QtCore.Qt.MatchFlag.MatchExactly)[0]
        assert welcome.flags() & qt_api.QtCore.Qt.ItemFlag.ItemIsEnabled and not welcome.isHidden()
        client.navigation_list.setCurrentItem(welcome)
        qtbot.mouseClick(client.navigation_list.viewport(), qt_api.QtCore.Qt.MouseButton.LeftButton,
                         pos=client.navigation_list.visualItemRect(welcome).center())
        assert client.tab_widget.currentWidget() is client.system_browser
        assert client.navigation_list.currentItem().text() == "Welcome"
        client.navigation_list.itemClicked.emit(disconnect)
        assert client.connections_list.count() == 1
        client.connections_list.setCurrentRow(0)
        assert client.tab_widget.currentWidget() is client.system_browser

    def test_sidebar_search_item_opens_user_system_search(
            self, qtbot, server_good_logon, widget, main_window, context):
        self.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)
        client = widget.client_window
        search = client.navigation_list.findItems("User System Search", qt_api.QtCore.Qt.MatchFlag.MatchExactly)[0]
        if not search.isHidden():
            client.navigation_list.itemClicked.emit(search)
            assert client.tab_widget.currentWidget() is client.search_tab
            assert client.navigation_list.currentItem() is search

    def test_sidebar_profile_bar_shows_the_user_and_requests_the_avatar_once(
            self, qtbot, server_good_logon, widget, main_window, context, monkeypatch):
        controller = context.get_controller("client_controller")
        requested = []
        monkeypatch.setattr(controller, "request_user_avatars", lambda *args: requested.append(args))
        session = context.get_local_session()
        monkeypatch.setattr(session, "_RemoteSession__user_id", "5")
        self.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)
        client = widget.client_window
        client.sync_navigation()
        client.sync_navigation()
        assert requested == [(session.id, ["5"])]
        assert client.profile_name.text() != ""
        assert client.profile_systems()[0].session_id == session.id
        controller.avatars_model.update(session.id, {5: "not-an-image"})
        client.sync_navigation()
        assert not client.profile_avatar.pixmap().isNull()
        with qtbot.waitSignal(client.settings_requested, timeout=1000):
            qtbot.mouseClick(client.settings_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

    def test_administrator_tab_reuses_startup_session_and_blocks_restricted_actions(
            self, qtbot, server_good_logon, widget, main_window, context):
        self.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)
        browser = widget.client_window.system_browser
        tabs = browser.remote_systems_tab_group
        session = context.get_local_session()
        administrator = tabs.widget(0)

        assert tabs.count() == 1
        assert tabs.tabText(0) == "Administrator: "
        assert administrator.session_id == session.id
        assert administrator.is_administrator
        assert set(SessionFactory.instance().all_sessions) == {session.id}
        for view in (administrator.welcome, administrator.messaging, administrator.chat,
                     administrator.notifications):
            assert view.session is session

        widget.client_window.tab_widget.setCurrentWidget(browser)
        for label in ("Disconnect", "Request Access"):
            button = browser.button_bar.get_button(label)
            assert not button.isEnabled()
            qtbot.mouseClick(button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        browser.disconnect_button_clicked_listener(browser.button_bar.get_button("Disconnect"))
        administrator.destroy_tab()
        administrator.select_content("Request Access")
        assert not administrator.access_request.isEnabled()
        assert not administrator.access_request.isVisible()
        assert administrator.welcome.isVisible()
        assert tabs.count() == 1
        assert SessionFactory.instance().get_session(session.id) is session
        assert session.network_status_model.connected
        for label in ("Welcome", "Messaging", "Chat", "Notifications"):
            assert browser.button_bar.get_button(label).isEnabled()

        qtbot.mouseClick(browser.button_bar.get_button("Notifications"), qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: len(server_good_logon.get_received_messages(
            matcher=MessageMatcherBuilder(False).having("targetAction", "GET_NOTIFICATIONS_FOR_USER").build())) > 0)
        widget.client_window.close()
        widget.client_on_click()
        assert tabs.count() == 1
        assert tabs.widget(0) is administrator

    def test_administrator_tab_name_tracks_system_properties(
            self, qtbot, server_good_logon, widget, main_window, context):
        self.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)
        tabs = widget.client_window.system_browser.remote_systems_tab_group
        properties_model = context.get_controller("admin_controller").system_props_model
        properties = SystemProperties()
        properties.set_system_name(1, "Electric Gypsy")
        properties_model.contents = properties
        assert tabs.tabText(0) == "Administrator: Electric Gypsy"

        properties.set_system_name(1, "Blue Tile Lounge")
        properties_model.contents = properties
        assert tabs.tabText(0) == "Administrator: Blue Tile Lounge"

    def test_systems_sidebar_collapses_and_restores_tab_space(
            self, qtbot, server_good_logon, widget, main_window, context):
        self.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)
        client_window = widget.client_window
        qtbot.waitUntil(lambda: client_window.isVisible())
        expanded_tab_width = client_window.tab_widget.width()

        qtbot.mouseClick(client_window.sidebar_toggle_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: client_window.systems_sidebar.isHidden())
        qtbot.waitUntil(lambda: client_window.tab_widget.width() > expanded_tab_width)
        assert not client_window.systems_list.isVisible()
        assert not client_window.connect_button.isVisible()
        assert not client_window.add_system_button.isVisible()
        assert not client_window.delete_system_button.isVisible()
        assert not client_window.update_system_button.isVisible()
        assert client_window.sidebar_toggle_button.arrowType() == qt_api.QtCore.Qt.ArrowType.RightArrow

        collapsed_tab_width = client_window.tab_widget.width()
        qtbot.mouseClick(client_window.sidebar_toggle_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: client_window.systems_sidebar.isVisible())
        qtbot.waitUntil(lambda: client_window.tab_widget.width() < collapsed_tab_width)
        assert client_window.sidebar_toggle_button.arrowType() == qt_api.QtCore.Qt.ArrowType.LeftArrow

    def test_list_all_users_opens_selected_session_view_and_refreshes(
            self, qtbot, server_good_logon, widget, main_window, context):
        self.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)
        browser = widget.client_window.system_browser
        widget.client_window.tab_widget.setCurrentWidget(browser)
        remote_tab = browser.remote_systems_tab_group.currentWidget()
        button = browser.button_bar.get_button("List All Users")
        assert button.isEnabled()
        qtbot.mouseClick(button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        matcher = MessageMatcherBuilder(False).having("targetAction", "GET_ALL_USERS_WITH_STATUS").build()
        qtbot.waitUntil(lambda: len(server_good_logon.get_received_messages(matcher=matcher)) == 1)
        assert remote_tab.user_list.isVisible()
        assert remote_tab.welcome.isHidden()
        assert remote_tab.button_bar_selected_name == "List All Users"
        request = json.loads(server_good_logon.get_received_messages(matcher=matcher)[0])
        server_good_logon.send_to_client(self.create_response_message(
            request_id=request["requestId"], target_action="GET_ALL_USERS_WITH_STATUS",
            payload=json.dumps([{
                "id": 8, "username": "Test User", "status": "ONLINE",
                "lastConnectionDate": "2026-10-17T13:00:00Z", "lastIpAddress": "127.0.0.1",
            }])))
        qtbot.waitUntil(lambda: remote_tab.user_list.users_table.rowCount() == 1)
        assert remote_tab.user_list.users_table.item(0, 0).text() == "Test User"
        assert remote_tab.user_list.users_table.item(0, 0).font().bold()
        qtbot.mouseClick(browser.button_bar.get_button("Welcome"), qt_api.QtCore.Qt.MouseButton.LeftButton)
        assert remote_tab.user_list.isHidden()
        qtbot.mouseClick(button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: len(server_good_logon.get_received_messages(matcher=matcher)) == 2)

    def test_failed_connection_shows_close_only_error(self, qtbot, server_good_logon, widget, main_window,
                                                      context, monkeypatch):
        self.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)
        TestRemoteClientWidget.select_list_box_item(qtbot, widget.client_window.systems_list, 0)

        client_controller = context.get_controller("client_controller")

        def refuse_connection(*args, **kwargs):
            raise ConnectionRefusedError(61, "Connection refused")

        monkeypatch.setattr(client_controller, "connect_to_remote", refuse_connection)
        qtbot.mouseClick(widget.client_window.connect_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        dialog = widget.client_window.connection_error_dialog
        assert dialog.isVisible()
        assert dialog.windowTitle() == "Connection Failed"
        summary = dialog.findChild(qt_api.QtWidgets.QLabel, "connection_error_summary")
        details = dialog.findChild(qt_api.QtWidgets.QLabel, "connection_error_details")
        assert "Blue Tile Lounge" in summary.text()
        assert "ConnectionRefusedError" in details.text()
        assert "Connection refused" in details.text()
        assert dialog.findChildren(qt_api.QtWidgets.QPushButton) == []
        assert dialog.windowFlags() & qt_api.QtCore.Qt.WindowType.WindowCloseButtonHint
        dialog.close()

    def test_failed_connection_discards_remote_session(self, context, monkeypatch):
        client_controller = context.get_controller("client_controller")
        sessions_before = set(SessionFactory.instance().all_sessions)

        def refuse_connection(self):
            raise ConnectionRefusedError(61, "Connection refused")

        monkeypatch.setattr(RemoteSession, "connect", refuse_connection)

        with pytest.raises(ConnectionRefusedError):
            client_controller.connect_to_remote("127.0.0.1", "65535", "1", "user", "password")

        assert set(SessionFactory.instance().all_sessions) == sessions_before

    @pytest.mark.parametrize("lost", [False, True])
    def test_connected_system_hides_connect_until_disconnect_or_loss(
            self, qtbot, server_good_logon, remote_server_good_logon, widget, main_window, context, lost):
        self.select_client_and_get_systems(
            qtbot, server_good_logon, widget, main_window, context, remote_server_good_logon.port)
        client = widget.client_window
        browser = client.system_browser
        self.select_list_box_item(qtbot, client.systems_list, 0)
        qtbot.mouseClick(client.connect_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: browser.remote_systems_tab_group.count() == 2)
        session_id = browser.remote_systems_tab_group.currentWidget().session_id
        qtbot.waitUntil(client.connect_button.isHidden)
        client.connect_button_clicked()
        assert browser.remote_systems_tab_group.count() == 2
        self.select_list_box_item(qtbot, client.systems_list, 1)
        assert client.connect_button.isVisible()
        self.select_list_box_item(qtbot, client.systems_list, 0)
        assert client.connect_button.isHidden()
        if lost:
            remote_server_good_logon.shutdown()
        else:
            qtbot.mouseClick(browser.button_bar.get_button("Disconnect"), qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(client.connect_button.isVisible, timeout=10000)
        assert browser.remote_systems_tab_group.count() == 1
        assert SessionFactory.instance().get_session(session_id) is None
        if lost:
            assert client.connection_error_dialog.isVisible()
            client.connection_error_dialog.close()

    def test_add_new_remote_system_good(self, qtbot, server_good_logon, widget, main_window, context):
        self.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)

        qtbot.mouseClick(widget.client_window.add_system_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        widget.client_window.add_system_dialog.password_input.setText("pencil")
        widget.client_window.add_system_dialog.user_name_input.setText("wargames")
        widget.client_window.add_system_dialog.user_id_input.setText("100")
        widget.client_window.add_system_dialog.ip_input.setText("localhost:1776")
        widget.client_window.add_system_dialog.name_input.setText("Wizard of War")

        qtbot.mouseClick(widget.client_window.add_system_dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.client_window.systems_list.count() == 3)

        QApplication.processEvents()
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
        assert payload["systemName"] == "Wizard of War"
        assert payload["ipAddress"] == "localhost:1776"
        assert payload["userId"] == "100"
        assert payload["userName"] == "wargames"
        assert payload["password"] == "pencil"
        assert not widget.client_window.add_system_dialog.isVisible()

    def test_delete_remote_system_good(self, qtbot, server_good_logon, widget, main_window, context):
        self.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)
        TestRemoteClientWidget.select_list_box_item(qtbot, widget.client_window.systems_list, 1)

        qtbot.waitUntil(lambda: widget.client_window.delete_system_button.isEnabled())
        qtbot.mouseClick(widget.client_window.delete_system_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        QApplication.processEvents()
        qtbot.wait(100)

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
        assert payload["addressBookId"] == 2

    def test_remote_system_refresh_preserves_selection_then_selects_first_after_removal(
            self, qtbot, server_good_logon, widget, main_window, context):
        self.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)
        client = widget.client_window
        model = context.get_controller("client_controller").remote_systems_model
        self.select_list_box_item(qtbot, client.systems_list, 1)

        model.contents = model.contents
        assert client.get_current_system_id() == "2"
        remaining = model.contents
        del remaining["2"]
        model.contents = remaining
        assert client.get_current_system_id() == "1"
        assert client.delete_system_button.isEnabled()

        context.get_controller("client_controller").received_all_remote_systems(self.create_response_message(
            request_id="get_all_systems", target_action="GET_ALL_ENTRIES",
            payload="No address books entries found", response_code="NOT_FOUND"))
        assert model.contents == {}
        assert client.systems_list.count() == 0
        assert client.systems_list.currentItem() is None
        assert not any(button.isEnabled() for button in (
            client.connect_button, client.delete_system_button, client.update_system_button))

    @pytest.mark.parametrize(("code", "payload", "message"), [
        ("INTERNAL_ERROR", "Server error", "server returned INTERNAL_ERROR"),
        ("OK", "not-json", "Unable to read remote systems response"),
        ("OK", "{}", "Unable to read remote systems response"),
        ("OK", "[{}]", "Unable to read remote systems response"),
    ])
    def test_remote_system_refresh_failure_retains_the_existing_list(
            self, qtbot, server_good_logon, widget, main_window, context, caplog, code, payload, message):
        self.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)
        controller = context.get_controller("client_controller")
        controller.received_all_remote_systems(self.create_response_message(
            request_id="get_all_systems", target_action="GET_ALL_ENTRIES",
            payload=payload, response_code=code))
        assert len(controller.remote_systems_model.contents) == 3
        assert widget.client_window.systems_list.count() == 3
        assert message in caplog.text

    def test_update_remote_system_good(self, qtbot, server_good_logon, widget, main_window, context):
        self.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)
        TestRemoteClientWidget.select_list_box_item(qtbot, widget.client_window.systems_list, 1)

        qtbot.waitUntil(lambda: widget.client_window.update_system_button.isEnabled())
        qtbot.mouseClick(widget.client_window.update_system_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        widget.client_window.update_system_dialog.password_input.setText("pencil")
        widget.client_window.update_system_dialog.user_name_input.setText("wargames")

        qtbot.mouseClick(widget.client_window.update_system_dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: widget.client_window.systems_list.count() == 3)

        QApplication.processEvents()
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
        assert payload["remoteLoginId"] is not None
        assert payload["addressBookId"] is not None
        assert payload["userName"] == "wargames"
        assert payload["password"] == "pencil"
        assert not widget.client_window.add_system_dialog.isVisible()

    def test_search(self, qtbot, server_good_logon, widget, main_window, context):
        self.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)

        widget.client_window.tab_widget.setCurrentIndex(0)
        search_tab = widget.client_window.tab_widget.currentWidget()
        search_tab.search_input.setText("abc")
        assert search_tab.search_button.isEnabled()
        properties = SystemProperties()
        properties.set_system_name(1, "Local Search System")
        context.get_controller("admin_controller").system_props_model.contents = properties
        qtbot.waitUntil(lambda: search_tab.search_button.isEnabled())

        qtbot.mouseClick(search_tab.search_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        QApplication.processEvents()
        qtbot.wait(100)

        search_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "FIND_USER")
                                                               .build())

        assert len(search_messages) > 0
        search_message = search_messages[0].decode("utf-8")
        search_message = json.loads(search_message)
        assert search_message["requestId"] == "system_search"
        assert search_message["targetKey"] == "SixDegreesComponent"
        assert search_message["payload"] is not None
        payload = base64.b64decode(search_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["originIpAddress"] == "192.168.0.0.1"
        assert payload["originSystemName"] == "Local Search System"
        assert payload["currentDepth"] == 0
        assert payload["maxDepth"] == 6
        assert payload["searchTerms"] == ["abc"]

    def test_search_update_results(self, qtbot, server_good_logon, widget, main_window, context):
        self.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)

        widget.client_window.tab_widget.setCurrentIndex(0)
        widget.client_window.tab_widget.currentWidget().search_input.setText("abc")
        qtbot.waitUntil(lambda: widget.client_window.tab_widget.currentWidget().search_button.isEnabled())

        qtbot.mouseClick(widget.client_window.tab_widget.currentWidget().search_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.client_window.tab_widget.currentWidget().update_search_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        QApplication.processEvents()
        qtbot.wait(100)

        qtbot.waitUntil(
            lambda: len(server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                                .having("targetAction", "FIND_USER_RESPONSE")
                                                                .build())) > 0
        )

        search_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "FIND_USER_RESPONSE")
                                                               .build())

        assert len(search_messages) > 0
        search_message = search_messages[0].decode("utf-8")
        search_message = json.loads(search_message)
        assert search_message["requestId"] == "system_search"
        assert search_message["targetKey"] == "SixDegreesComponent"
        assert search_message["payload"] == ""

        assert not widget.client_window.tab_widget.currentWidget().search_button.isEnabled()

    def test_search_received_update_results_doesnt_enable_search_button(self, qtbot, server_good_logon, widget, main_window, context):
        self.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)

        widget.client_window.tab_widget.setCurrentIndex(0)
        widget.client_window.tab_widget.currentWidget().search_input.setText("abc")
        qtbot.waitUntil(lambda: widget.client_window.tab_widget.currentWidget().search_button.isEnabled())

        qtbot.mouseClick(widget.client_window.tab_widget.currentWidget().search_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.client_window.tab_widget.currentWidget().update_search_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        QApplication.processEvents()
        qtbot.wait(100)

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="system_search", processing_key="no_reply", originator="SixDegreesComponent",
            target_action="FIND_USER_RESPONSE", payload=USER_SEARCH_SINGLE_RESPONSE, response_code="OK"))

        TestRemoteClientWidget.wait_for_search_results(qtbot, widget, context, 1)
        assert not widget.client_window.tab_widget.currentWidget().search_button.isEnabled()

    def test_search_received_final_results_does_enable_search_button(self, qtbot, server_good_logon, widget, main_window, context):
        self.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)

        widget.client_window.tab_widget.setCurrentIndex(0)
        widget.client_window.tab_widget.currentWidget().search_input.setText("abc")
        qtbot.waitUntil(lambda: widget.client_window.tab_widget.currentWidget().search_button.isEnabled())

        qtbot.mouseClick(widget.client_window.tab_widget.currentWidget().search_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.client_window.tab_widget.currentWidget().update_search_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        QApplication.processEvents()
        qtbot.wait(100)

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="system_search", processing_key="no_reply", originator="SixDegreesComponent",
            target_action="FIND_USER", payload=USER_SEARCH_SINGLE_RESPONSE, response_code="OK"))

        TestRemoteClientWidget.wait_for_search_results(qtbot, widget, context, 1)
        assert widget.client_window.tab_widget.currentWidget().search_button.isEnabled()

    def test_search_received_results_are_not_duplicated_in_view(self, qtbot, server_good_logon, widget, main_window, context):
        self.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)

        widget.client_window.tab_widget.setCurrentIndex(0)
        widget.client_window.tab_widget.currentWidget().search_input.setText("abc")
        qtbot.waitUntil(lambda: widget.client_window.tab_widget.currentWidget().search_button.isEnabled())

        qtbot.mouseClick(widget.client_window.tab_widget.currentWidget().search_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.client_window.tab_widget.currentWidget().update_search_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        QApplication.processEvents()
        qtbot.wait(100)

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="system_search", processing_key="no_reply", originator="SixDegreesComponent",
            target_action="FIND_USER", payload=USER_SEARCH_MULTIPLE_RESPONSE_WITH_DUPES, response_code="OK"))

        TestRemoteClientWidget.wait_for_search_results(qtbot, widget, context, 2)
        assert widget.client_window.tab_widget.currentWidget().search_button.isEnabled()

    def test_search_results_name_the_system_each_user_was_found_on(self, qtbot, server_good_logon, widget, main_window, context):
        self.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)

        widget.client_window.tab_widget.setCurrentIndex(0)
        widget.client_window.tab_widget.currentWidget().search_input.setText("abc")
        qtbot.waitUntil(lambda: widget.client_window.tab_widget.currentWidget().search_button.isEnabled())
        qtbot.mouseClick(widget.client_window.tab_widget.currentWidget().search_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        QApplication.processEvents()
        qtbot.wait(100)

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="system_search", processing_key="no_reply", originator="SixDegreesComponent",
            target_action="FIND_USER", payload=USER_SEARCH_RESPONSE_WITH_MATCH_SYSTEMS, response_code="OK"))

        TestRemoteClientWidget.wait_for_search_results(qtbot, widget, context, 3)
        results = widget.client_window.tab_widget.currentWidget().results_list
        assert sorted(results.item(i).text() for i in range(results.count())) == [
            "[ 10.0.0.2:1777 ]  [ Bravo ]  [ John,Smith:10.0.50.9 ]",
            "[ 10.0.0.3:1778 ]  [ Charlie ]  [ John,Smith:10.0.50.9 ]",
            "[ Responding System UNKNOWN ]  [ Responding System Name UNKNOWN ]  [ AdminGUI,User:10.0.0.1 ]",
        ]

    def test_search_results_keep_users_from_systems_sharing_a_name_and_address(self, qtbot, server_good_logon, widget,
                                                                                main_window, context):
        self.select_client_and_get_systems(qtbot, server_good_logon, widget, main_window, context)

        widget.client_window.tab_widget.setCurrentIndex(0)
        widget.client_window.tab_widget.currentWidget().search_input.setText("joe")
        qtbot.waitUntil(lambda: widget.client_window.tab_widget.currentWidget().search_button.isEnabled())
        qtbot.mouseClick(widget.client_window.tab_widget.currentWidget().search_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        QApplication.processEvents()
        qtbot.wait(100)

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="system_search", processing_key="no_reply", originator="SixDegreesComponent",
            target_action="FIND_USER", payload=USER_SEARCH_RESPONSE_WITH_TWIN_SYSTEMS, response_code="OK"))

        TestRemoteClientWidget.wait_for_search_results(qtbot, widget, context, 2)
        results = widget.client_window.tab_widget.currentWidget().results_list
        assert [results.item(i).system_id for i in range(results.count())] == ["id-1", "id-2"]

    def test_get_available_services(self, qtbot, server_good_logon, widget, main_window, context):
        TestRemoteClientWidget.connect_and_login(qtbot, main_window, widget, context)
        qtbot.waitUntil(lambda: widget.centralwidget.isEnabled())
        widget.skip_network_timer = True

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="get_all_systems", processing_key="no_reply", originator="EventComponent",
            target_action="GET_AVAILABLE_SERVICES", payload=AVAILABLE_SERVICES_PAYLOAD, response_code="OK"))

        assert widget._UiMainWindow__context._ApplicationContext__controllers["main_controller"]._MainController__local_session is not None
        session = widget._UiMainWindow__context._ApplicationContext__controllers["main_controller"]._MainController__local_session
        assert session.available_services_model is not None
        qtbot.waitUntil(lambda: len(session.available_services_model.contents.get("availableServices", [])) == 1)
        assert session.available_services_model.contents is not None
        svcs = session.available_services_model.contents["availableServices"]
        print(f"available services in model: {svcs}")
        assert len(svcs) == 1
        assert svcs[0]["id"] == 1
        assert svcs[0]["componentName"] == "SixDegreesComponent"
        assert svcs[0]["targetAction"] == "FIND_USER"
        assert svcs[0]["description"] == "Search for users across known systems."
