# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from io import StringIO
import json
import threading
from unittest.mock import Mock

import pytest

from PyQt6 import QtGui, QtWidgets
from pytestqt.qt_compat import qt_api

from SubSpace_Gui_Main import QtLogStream
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.services.messaging.Protocol import ProtocolFramingError
from tests.base_server_test_with_ui import BaseServerTestWithUi
from tests.view.view_data import NOTIFICATION_EVENT
from utils.color_scheme import status_color
from utils.version import UI_VERSION
from view.custom_ui_components.custom_ui_controls.button_bar import ButtonBar


class TestMainControlBar(BaseServerTestWithUi):

    def test_compact_controls_occupy_fourth_status_column(
            self, qtbot, widget, context, main_window, monkeypatch):
        controller = context.get_controller("main_controller")
        monkeypatch.setattr(controller, "connect_to_subspace", Mock())
        monkeypatch.setattr(context.get_local_session().network, "send_bytes", Mock())
        qtbot.addWidget(main_window)
        main_window.show()
        widget.show_status_window()
        controller.system_status_model.contents = {}
        context.get_local_session().available_services_model.contents = {"availableServices": [
            {"componentName": "AdminComponent", "targetAction": "COMPACT_DATABASE"}]}
        controller.network_status_model.connected = True
        widget.update_compact_controls()
        widget.update_last_compact()
        widget.compact_status.setText("Compact completed: 2 chat rooms removed.")
        qtbot.waitUntil(lambda: widget.system_status_panel.isVisible())
        layout = widget.system_status_panel.layout()
        assert layout.itemAtPosition(0, 9).widget() is widget.compact_panel
        for width in (1100, 2200, 1100):
            main_window.resize(width, 1000)
            QtWidgets.QApplication.processEvents()
            assert widget.compact_panel.x() > widget.downloads_today_value.geometry().right()
            for control in (widget.compact_button, widget.last_compact_value, widget.compact_status):
                assert control.parentWidget() is widget.compact_panel
                assert widget.compact_panel.rect().contains(control.geometry())
            assert widget.compact_button.size() == widget.compact_button.sizeHint()
            assert widget.last_compact_value.y() > widget.compact_button.geometry().bottom()
            assert widget.compact_status.y() > widget.last_compact_value.geometry().bottom()

    def test_compact_button_requires_permission_and_confirmation(
            self, qtbot, widget, context, main_window, monkeypatch):
        controller = context.get_controller("main_controller")
        session = context.get_local_session()
        monkeypatch.setattr(controller, "connect_to_subspace", Mock())
        monkeypatch.setattr(session.network, "send_bytes", Mock())
        run = Mock()
        monkeypatch.setattr(controller, "compact_database", run)
        qtbot.addWidget(main_window)
        main_window.show()
        session.network_status_model.connected = True
        assert not widget.compact_button.isEnabled()
        session.available_services_model.contents = {"availableServices": [
            {"componentName": "AdminComponent", "targetAction": "COMPACT_DATABASE"}]}
        qtbot.waitUntil(lambda: widget.compact_button.isEnabled())
        monkeypatch.setattr(QtWidgets.QMessageBox, "question", Mock(return_value=QtWidgets.QMessageBox.StandardButton.No))
        widget.compact_button.click()
        run.assert_not_called()
        monkeypatch.setattr(QtWidgets.QMessageBox, "question", Mock(return_value=QtWidgets.QMessageBox.StandardButton.Yes))
        widget.compact_button.click()
        run.assert_called_once()
        assert widget.compact_status.text() == "Compacting database..."
        controller.compact_completed.emit(False, "Compact failed")
        assert widget.compact_status.text() == "Compact failed"
        assert widget.last_compact_value.text().startswith("Last compact: ")
        session.network_status_model.connected = False
        assert not widget.compact_button.isEnabled()

    def test_startup_progress_keeps_dashboard_hidden_and_ui_responsive(
            self, qtbot, widget, main_window, context, monkeypatch):
        release = threading.Event()
        session = context.get_local_session()

        def connect():
            session.network.connection_progress.emit(35)
            assert release.wait(5)
            session.network.connection_progress.emit(70)

        connect_mock = Mock(side_effect=connect)
        monkeypatch.setattr(context.get_controller("main_controller"), "connect_to_subspace", connect_mock)
        qtbot.addWidget(main_window)
        widget.start()
        startup = widget.startup_progress
        qtbot.addWidget(startup)
        try:
            qtbot.waitUntil(lambda: startup.progress_bar.value() == 35)
            assert startup.isVisible()
            assert not main_window.isVisible()
            assert not startup.progress_bar.isTextVisible()
            assert len(startup.findChildren(QtWidgets.QProgressBar)) == 1
            assert not startup.findChildren(QtWidgets.QAbstractButton)
            assert startup.width() == 320
            heartbeat = Mock()
            qt_api.QtCore.QTimer.singleShot(0, heartbeat)
            qtbot.waitUntil(lambda: heartbeat.called)
            widget.start()
            connect_mock.assert_called_once_with()
        finally:
            release.set()
            assert startup.worker.wait(5000)
        qtbot.waitUntil(lambda: startup.progress_bar.value() == 85)
        assert not main_window.isVisible()
        session.remote_system_connected.emit()
        qtbot.waitUntil(main_window.isVisible)
        assert startup.progress_bar.value() == 100
        assert not startup.isVisible()

    @pytest.mark.parametrize("with_login", [True, False])
    def test_startup_progress_connects_and_reveals_dashboard(
            self, qtbot, server_good_logon, widget, main_window, context, monkeypatch, with_login):
        if not with_login:
            monkeypatch.setattr(context.get_local_session(), "_RemoteSession__password", "")
        qtbot.addWidget(main_window)
        widget.start()
        startup = widget.startup_progress
        qtbot.addWidget(startup)
        assert not main_window.isVisible()
        qtbot.waitUntil(main_window.isVisible)
        assert startup.progress_bar.value() == 100
        assert not startup.isVisible()
        assert context.get_local_session().network_status_model.connected
        assert widget.centralwidget.isEnabled()
        assert widget.client_window is not None
        assert widget.admin_host is not None
        assert startup.worker.wait(5000)

    def test_startup_progress_failure_reveals_existing_error_display(
            self, qtbot, widget, main_window, context, monkeypatch):
        monkeypatch.setattr(context.get_controller("main_controller"), "connect_to_subspace",
                            Mock(side_effect=ConnectionRefusedError("Connection refused")))
        qtbot.addWidget(main_window)
        widget.start()
        startup = widget.startup_progress
        qtbot.addWidget(startup)
        qtbot.waitUntil(main_window.isVisible)
        assert not startup.isVisible()
        assert startup.progress_bar.value() < 100
        assert "Connection refused" in widget.statusbar.currentMessage()
        assert startup.worker.wait(5000)

    def test_startup_progress_login_timeout_shows_error(
            self, qtbot, widget, main_window, context, monkeypatch):
        monkeypatch.setattr(context.get_controller("main_controller"), "connect_to_subspace", Mock())
        qtbot.addWidget(main_window)
        widget.start()
        startup = widget.startup_progress
        qtbot.addWidget(startup)
        startup._StartupProgress__login_timeout.setInterval(10)
        qtbot.waitUntil(main_window.isVisible)
        assert not startup.isVisible()
        assert "Timed out waiting for the server login response" in widget.statusbar.currentMessage()
        assert not context.get_local_session().network_status_model.connected
        assert startup.worker.wait(5000)

    def test_startup_progress_rejected_login_shows_error(
            self, qtbot, server_good_logon, widget, main_window, context):
        server_good_logon.matcher_response = [
            BaseServerTestWithUi.server_version_matcher_response(),
            (MessageMatcherBuilder(False).having("targetAction", "LOGON").build(),
             self.create_response_message(target_action="LOGON", response_code="BAD_REQUEST",
                                          error_message="Invalid credentials"))
        ]
        qtbot.addWidget(main_window)
        widget.start()
        startup = widget.startup_progress
        qtbot.addWidget(startup)
        qtbot.waitUntil(main_window.isVisible)
        assert not startup.isVisible()
        assert startup.progress_bar.value() < 100
        assert "Invalid credentials" in widget.statusbar.currentMessage()
        assert startup.worker.wait(5000)

    @pytest.mark.parametrize("error", [
        ConnectionRefusedError("Connection refused"),
        TimeoutError("Connection timed out"),
        OSError("Host not found"),
        ValueError("Invalid server public key"),
        TypeError("Server closed during handshake"),
        ProtocolFramingError("Invalid handshake frame"),
    ])
    def test_connection_failure_keeps_window_open(self, qtbot, widget, main_window, context, monkeypatch, error):
        qtbot.addWidget(main_window)
        monkeypatch.setattr(context.get_controller("main_controller"), "connect_to_subspace",
                            Mock(side_effect=error))
        main_window.show()
        qtbot.waitUntil(lambda: "Connection failed:" in widget.statusbar.currentMessage())
        assert main_window.isVisible()
        assert not widget.centralwidget.isEnabled()
        assert not widget.notifications_panel.isEnabled()
        assert not widget.admin_action.isVisible()
        assert not widget.system_status_refresh_timer.isActive()
        assert not context.get_local_session().network.is_ready()
        assert str(error) in widget.statusbar.currentMessage()
        assert str(error) in widget.application_log.toPlainText()

    def test_startup_connection_is_attempted_only_once(self, qtbot, widget, main_window, context, monkeypatch):
        connect = Mock(side_effect=ConnectionRefusedError("Connection refused"))
        monkeypatch.setattr(context.get_controller("main_controller"), "connect_to_subspace", connect)
        qtbot.addWidget(main_window)
        main_window.show()
        qtbot.waitUntil(lambda: "Connection failed:" in widget.statusbar.currentMessage())
        assert "restart the UI" in widget.statusbar.currentMessage()
        assert not context.get_local_session().network.is_ready()
        main_window.hide()
        main_window.show()
        qtbot.wait(50)
        connect.assert_called_once_with()
        assert main_window.isVisible()
        assert not widget.system_status_refresh_timer.isActive()

    def test_rejected_login_keeps_window_open(
            self, qtbot, server_good_logon, widget, main_window, context):
        server_good_logon.matcher_response = [
            BaseServerTestWithUi.server_version_matcher_response(),
            (MessageMatcherBuilder(False).having("targetAction", "LOGON").build(),
             self.create_response_message(target_action="LOGON", response_code="BAD_REQUEST",
                                          error_message="Invalid credentials"))
        ]
        qtbot.addWidget(main_window)
        main_window.show()
        qtbot.waitUntil(lambda: "Connection failed:" in widget.statusbar.currentMessage())
        assert main_window.isVisible()
        assert "Invalid credentials" in widget.application_log.toPlainText()
        assert not context.get_local_session().network.is_ready()
        assert not widget.system_status_refresh_timer.isActive()

    def test_incompatible_server_version_aborts_before_logon(
            self, qtbot, server_good_logon, widget, main_window, context):
        server_good_logon.matcher_response = [BaseServerTestWithUi.server_version_matcher_response("999.0.0")] + \
            server_good_logon.matcher_response[1:]
        qtbot.addWidget(main_window)
        main_window.show()
        qtbot.waitUntil(lambda: "Connection failed:" in widget.statusbar.currentMessage())
        qtbot.waitUntil(lambda: widget.version_incompatible_dialog is not None
                        and widget.version_incompatible_dialog.isVisible())
        message = widget.version_incompatible_dialog.text()
        assert widget.version_incompatible_dialog.icon() == QtWidgets.QMessageBox.Icon.Critical
        assert "the server is version 999.0.0 but this UI is version " + UI_VERSION in message
        assert "major and minor numbers must match" in message
        assert "Incompatible server version" in widget.application_log.toPlainText()
        assert server_good_logon.get_received_messages(
            MessageMatcherBuilder(False).having("targetAction", "LOGON").build()) == []
        assert not context.get_local_session().network.is_ready()
        assert not widget.centralwidget.isEnabled()
        assert not widget.system_status_refresh_timer.isActive()
        widget.show_version_incompatible("second failure")
        assert widget.version_incompatible_dialog.text() == "second failure"

    def test_status_refresh_after_closed_socket_stops_polling(
            self, qtbot, server_good_logon, widget, main_window, context):
        self.connect_and_login(qtbot, main_window, widget, context)
        session = context.get_local_session()
        session.network.close()
        context.get_controller("main_controller").request_system_status()
        assert not session.network_status_model.connected
        assert not widget.system_status_refresh_timer.isActive()
        assert main_window.isVisible()

    def test_client_notification_button_uses_attention_colors_for_unread_notifications(self):
        button_bar = ButtonBar(True, "Welcome", "Notifications")
        notifications_button = button_bar.get_button("Notifications")

        button_bar.highlight_button("Welcome")
        button_bar.set_notification_unread(True)
        assert "color: {};".format(status_color("attention").name()) in notifications_button.styleSheet()
        assert "background-color:" not in notifications_button.styleSheet()

        button_bar.highlight_button("Notifications")
        assert "color: {};".format(status_color("attention_selected").name()) in notifications_button.styleSheet()
        assert "background-color: palette(highlight)" in notifications_button.styleSheet()

        button_bar.set_notification_unread(False)
        assert "background-color: palette(highlight)" in notifications_button.styleSheet()
        assert "color: {};".format(status_color("attention_selected").name()) not in notifications_button.styleSheet()

    def test_compact_controls_and_application_log(self, qtbot, widget, main_window):
        assert main_window.minimumWidth() == 900
        assert main_window.maximumWidth() > main_window.minimumWidth()
        assert {button.text() for button in widget.main_panel.findChildren(QtWidgets.QPushButton)} == {
            "Network Messages", "Compact Database"}
        assert widget.messages_button.sizePolicy().horizontalPolicy() == QtWidgets.QSizePolicy.Policy.Maximum
        assert widget.messages_button.sizePolicy().verticalPolicy() == QtWidgets.QSizePolicy.Policy.Fixed
        assert widget.messages_button.minimumWidth() == 0
        assert not hasattr(widget, "connect_button")
        assert not hasattr(widget, "shutdown_button")
        assert widget.notifications_panel.isAncestorOf(widget.refresh_notifications_button)
        assert widget.main_panel.isAncestorOf(widget.application_log)
        assert widget.main_panel.isAncestorOf(widget.rocket_illustration)
        assert widget.rocket_illustration.width() == 55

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

        widget.show_status_window()
        qtbot.mouseClick(widget.log_toggle_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        assert widget.application_log.isHidden()
        assert widget.log_toggle_button.arrowType() == qt_api.QtCore.Qt.ArrowType.RightArrow
        qtbot.mouseClick(widget.log_toggle_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        assert not widget.application_log.isHidden()

    def test_application_log_respects_configured_utf8_byte_limit(self, qtbot, widget):
        widget.application_log.clear()
        widget.max_log_size_bytes = 12
        widget._application_log_size_bytes = 0

        widget.append_log_text("abcdefghij")
        widget.append_log_text("ééé")

        content = widget.application_log.toPlainText()
        assert len(content.encode("utf-8")) <= 12
        assert content.endswith("éé")

    def test_admin_forms_remain_accessible_in_compact_tiles(
            self, qtbot, server_good_logon, widget, main_window, context):
        TestMainControlBar.connect_and_login(qtbot, main_window, widget, context)
        widget.admin_host.show()
        widget.admin_host.resize(1100, 720)
        tabs = widget.admin_window.tab_widget
        for index, action_name, field_name in (
                (0, "system_info_submit_button", "owner_name_edit"),
                (4, "submit_button", "assigned_roles_list"),
                (5, "submit_role_button", "accessible_plugins_list")):
            tabs.setCurrentIndex(index)
            qt_api.QtWidgets.QApplication.processEvents()
            tab = tabs.currentWidget()
            action = getattr(tab, action_name)
            field = getattr(tab, field_name)
            assert action.isVisible() == action.isEnabled()
            action.setEnabled(True)
            qt_api.QtWidgets.QApplication.processEvents()
            assert action.isVisible()
            qtbot.wait(20)
            for control in (action, field):
                rect = qt_api.QtCore.QRect(control.mapTo(tab, qt_api.QtCore.QPoint()), control.size())
                assert tab.rect().contains(rect)
            for scroll in tab.findChildren(QtWidgets.QScrollArea):
                assert scroll.horizontalScrollBarPolicy() == qt_api.QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff
                assert scroll.verticalScrollBarPolicy() == qt_api.QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff

    def test_system_status_displayed_after_connection(self, qtbot, server_good_logon, widget, main_window, context):
        assert not widget.system_status_panel.isVisible()
        TestMainControlBar.connect_and_login(qtbot, main_window, widget, context)
        widget.show_status_window()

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
            payload=json.dumps({"connectedUsers": 3, "loggedInUsers": 1, "notLoggedInUsers": 2,
                                "totalUsers": 12, "totalMessages": 345, "totalChatRooms": 6,
                                "totalFiles": 18, "uploadsToday": 4, "downloadsToday": 7,
                                "databaseSizeBytes": 5 * 1024 * 1024 + 512 * 1024,
                                "databasePath": "/srv/subspace/data/subspace_db.sqlite"}),
            response_code="OK"))

        qtbot.waitUntil(lambda: widget.system_status_panel.isVisible())
        assert widget.connected_users_value.text() == "3"
        assert widget.logged_in_users_value.text() == "1"
        assert widget.not_logged_in_users_value.text() == "2"
        assert widget.total_users_value.text() == "12"
        assert widget.total_messages_value.text() == "345"
        assert widget.total_chat_rooms_value.text() == "6"
        assert widget.total_files_value.text() == "18"
        assert widget.uploads_today_value.text() == "4"
        assert widget.downloads_today_value.text() == "7"
        assert widget.server_version_value.text() == UI_VERSION
        assert isinstance(widget.server_version_value, QtWidgets.QLabel)
        layout = widget.system_status_panel.layout()
        assert layout.itemAtPosition(2, 6).widget().text() == "Server version"
        for column, values in (
                (1, (widget.connected_users_value, widget.logged_in_users_value, widget.not_logged_in_users_value)),
                (4, (widget.total_users_value, widget.total_messages_value,
                     widget.total_chat_rooms_value, widget.total_files_value)),
                (7, (widget.uploads_today_value, widget.downloads_today_value, widget.server_version_value))):
            for row, value in enumerate(values):
                assert layout.itemAtPosition(row, column).widget() is value
        assert widget.database_size_value.text() == "5.5 MB"
        assert widget.database_path_value.text() == "/srv/subspace/data/subspace_db.sqlite"
        assert widget.database_path_value.toolTip() == "/srv/subspace/data/subspace_db.sqlite"
        assert widget.database_path_value.isReadOnly()
        assert widget.system_status_panel.height() >= widget.system_status_panel.minimumSizeHint().height()
        for value in (widget.connected_users_value, widget.logged_in_users_value,
                      widget.not_logged_in_users_value, widget.total_users_value,
                      widget.total_messages_value, widget.total_chat_rooms_value,
                      widget.total_files_value, widget.uploads_today_value, widget.downloads_today_value,
                      widget.database_size_value, widget.database_path_value, widget.server_version_value):
            assert value.isVisible()
            assert value.parentWidget().rect().contains(value.geometry())
        # Metric groups share rows beside the rocket.
        for session, total in ((widget.connected_users_value, widget.total_users_value),
                               (widget.logged_in_users_value, widget.total_messages_value),
                               (widget.not_logged_in_users_value, widget.total_chat_rooms_value)):
            assert session.geometry().center().y() == total.geometry().center().y()
            assert session.geometry().right() < total.geometry().left()
        assert widget.connected_users_value.y() < widget.logged_in_users_value.y() < \
            widget.not_logged_in_users_value.y()
        panel = widget.main_panel

        def in_panel(child):
            return qt_api.QtCore.QRect(child.mapTo(panel, qt_api.QtCore.QPoint(0, 0)), child.size())

        assert in_panel(widget.system_status_scroll).right() < in_panel(widget.rocket_illustration).left()
        assert in_panel(widget.system_status_panel).top() < in_panel(widget.rocket_illustration).bottom()
        database = in_panel(widget.database_status_panel)
        assert database.top() > in_panel(widget.rocket_illustration).bottom()
        assert database.top() > in_panel(widget.system_status_panel).bottom()
        assert database.right() >= in_panel(widget.rocket_illustration).left()
        assert database.bottom() < in_panel(widget.application_log).top()
        size_label = widget.database_status_panel.layout().itemAt(0).widget()
        session_label = widget.system_status_panel.layout().itemAtPosition(0, 0).widget()
        assert size_label.mapTo(panel, qt_api.QtCore.QPoint(0, 0)).x() == \
            session_label.mapTo(panel, qt_api.QtCore.QPoint(0, 0)).x()
        assert size_label.width() == session_label.width()
        widget.status_window.resize(widget.status_window.minimumSizeHint())
        qt_api.QtWidgets.QApplication.processEvents()
        for label in (*widget.system_status_panel.findChildren(QtWidgets.QLabel),
                      *widget.database_status_panel.findChildren(QtWidgets.QLabel)):
            assert label.width() >= label.sizeHint().width(), label.text()
        assert in_panel(widget.system_status_scroll).right() < in_panel(widget.rocket_illustration).left()

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="system_status", processing_key="no_reply", originator="AdminComponent",
            target_action="GET_SYSTEM_STATUS",
            payload=json.dumps({"connectedUsers": 1, "loggedInUsers": 1, "notLoggedInUsers": 0,
                                "totalMessages": None}),
            response_code="OK"))
        qtbot.waitUntil(lambda: widget.connected_users_value.text() == "1")
        for value in (widget.total_users_value, widget.total_messages_value, widget.total_chat_rooms_value,
                      widget.database_size_value, widget.database_path_value):
            assert value.text() == "Unavailable"
        assert widget.database_path_value.toolTip() == ""

        context.get_controller("main_controller").network_status_model.connected = False
        qtbot.waitUntil(lambda: not widget.system_status_refresh_timer.isActive())
        assert not widget.system_status_panel.isVisible()
        assert not widget.database_status_panel.isVisible()

    def test_logon(self, qtbot, server_good_logon, widget, main_window, context):
        assert not widget.centralwidget.isEnabled()
        assert not widget.notifications_panel.isEnabled()
        TestMainControlBar.connect_and_login(qtbot, main_window, widget, context)

        assert widget.centralwidget.isEnabled()
        assert widget.notifications_panel.isEnabled()
        logons = server_good_logon.get_received_messages(
            matcher=MessageMatcherBuilder(False).having("targetAction", "LOGON").build())
        assert len(logons) == 1

    def test_closing_dashboard_does_not_send_server_shutdown(
            self, qtbot, server_good_logon, widget, main_window, context):
        TestMainControlBar.connect_and_login(qtbot, main_window, widget, context)
        main_window.close()
        assert not hasattr(context.get_controller("main_controller"), "shutdown")
        assert server_good_logon.get_received_messages(
            matcher=MessageMatcherBuilder(False).having("targetAction", "SHUTDOWN").build()) == []

    def test_events_notification_indicator(self, qtbot, server_good_logon, widget, main_window, context):
        TestMainControlBar.connect_and_login(qtbot, main_window, widget, context)
        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="EventDispatchComponent10", processing_key="no_reply", originator="EventComponent",
            target_action="send", payload=NOTIFICATION_EVENT, response_code="OK"))
        qtbot.waitUntil(
            lambda: widget.notification_indicator.palette().color(QtGui.QPalette.ColorRole.WindowText).name() == status_color("attention").name())
        assert widget.notification_indicator.text() == "New notifications"
        qtbot.mouseClick(widget.refresh_notifications_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        assert widget.notification_indicator.text() == ""
        assert widget.notification_indicator.palette().color(QtGui.QPalette.ColorRole.WindowText).name() != status_color("attention").name()

    def test_unified_window_has_status_and_settings_actions_only_until_admin_is_allowed(
            self, qtbot, widget, main_window, context):
        qtbot.addWidget(main_window)
        main_window.show()
        assert main_window.windowTitle() == "SubSpace"
        assert main_window.minimumWidth() == 900
        assert [action.text() for action in widget.toolbar.actions() if action.text()] == [
            "Status && Notifications", "Manage System…", "Settings…"]
        assert not widget.admin_action.isVisible()
        assert not widget.status_window.isVisible()
        widget.status_action.trigger()
        assert widget.status_window.isVisible()
        assert widget.status_window.isAncestorOf(widget.application_log)

    def test_admin_action_follows_connection_and_service_availability(
            self, qtbot, server_good_logon, widget, main_window, context):
        TestMainControlBar.connect_and_login(qtbot, main_window, widget, context)
        model = context.get_local_session().available_services_model
        model.contents = {"availableServices": [
            {"componentName": "AdminComponent", "targetAction": "SET_PROPERTIES_BY_ID"}]}
        model.available_services_model_changed.emit()
        assert widget.admin_action.isVisible()
        widget.admin_action.trigger()
        assert widget.admin_host.isVisible()
        model.contents = {"availableServices": []}
        model.available_services_model_changed.emit()
        assert not widget.admin_action.isVisible()
        assert not widget.admin_host.isVisible()
        widget.show_admin_window()
        assert not widget.admin_host.isVisible()

    def test_show_admin_window_is_inert_before_connecting(self, qtbot, widget, main_window):
        assert widget.admin_host is None
        widget.show_admin_window()

    def test_admin_host_switches_panes_from_its_toolbar(
            self, qtbot, server_good_logon, widget, main_window, context):
        TestMainControlBar.connect_and_login(qtbot, main_window, widget, context)
        host = widget.admin_host
        tabs = widget.admin_window.tab_widget
        assert tabs.tabBar().isHidden()
        actions = host.toolbar.actions()
        assert [action.text() for action in actions] == [tabs.tabText(i) for i in range(tabs.count())]
        actions[2].trigger()
        assert tabs.currentIndex() == 2
        tabs.setCurrentIndex(1)
        assert actions[1].isChecked() and not actions[2].isChecked()
        host.show()
        host.close()
        assert not host.isVisible()

    def test_preferences_opens_a_single_settings_window_with_the_connected_systems(
            self, qtbot, server_good_logon, widget, main_window, context):
        TestMainControlBar.connect_and_login(qtbot, main_window, widget, context)
        assert widget.settings_window is None
        widget.settings_action.trigger()
        first = widget.settings_window
        assert first.isVisible()
        widget.client_window.settings_requested.emit()
        assert widget.settings_window is first
        assert first.system_combo.count() == len(widget.client_window.profile_systems())

    def test_settings_requested_before_the_client_exists_lists_no_systems(self, qtbot, widget, main_window):
        widget.show_settings_window()
        assert widget.settings_window.system_combo.count() == 0

    def test_minimizing_shows_a_live_ribbon_and_restoring_hides_it(
            self, qtbot, server_good_logon, widget, main_window, context):
        TestMainControlBar.connect_and_login(qtbot, main_window, widget, context)
        widget.ribbon.show_status({"connectedUsers": 4})
        assert widget.ribbon.state_label.text() == "● Connected"
        main_window.showMinimized()
        qtbot.waitUntil(widget.ribbon.isVisible)
        widget.ribbon.restore_requested.emit()
        assert not widget.ribbon.isVisible()
        assert not main_window.isMinimized()

    def test_ribbon_tracks_status_and_disconnects(
            self, qtbot, server_good_logon, widget, main_window, context):
        TestMainControlBar.connect_and_login(qtbot, main_window, widget, context)
        context.get_controller("main_controller").system_status_model.contents = {
            "connectedUsers": 6, "loggedInUsers": 2, "notLoggedInUsers": 4}
        widget.system_status_change()
        assert widget.ribbon.metric_labels["connectedUsers"][1].text().endswith("6")
        context.get_controller("main_controller").network_status_model.connected = False
        qtbot.waitUntil(lambda: widget.ribbon.state_label.text() == "○ Not connected")
        assert widget.ribbon.metric_labels["connectedUsers"][1].isHidden()

    def test_status_action_flags_unread_notifications(
            self, qtbot, server_good_logon, widget, main_window, context):
        TestMainControlBar.connect_and_login(qtbot, main_window, widget, context)
        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="EventDispatchComponent10", processing_key="no_reply", originator="EventComponent",
            target_action="send", payload=NOTIFICATION_EVENT, response_code="OK"))
        qtbot.waitUntil(lambda: widget.status_action.text() == "Status && Notifications ●")
        qtbot.mouseClick(widget.refresh_notifications_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        assert widget.status_action.text() == "Status && Notifications"
