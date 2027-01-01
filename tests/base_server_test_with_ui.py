# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
from dataclasses import replace
from pathlib import Path
import socket
import string
from time import sleep

import pytest
from PyQt6 import QtWidgets
from PyQt6.QtWidgets import QApplication
from pytestqt.qt_compat import qt_api

from application_context import ApplicationContext
from config import load_config
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.services.messaging.Protocol import Protocol
from controller.services.session.session_factory import SessionFactory
from tests.tools.mock_server import MockServer
from tools.network_message_container import MessageWrapper
from utils.version import UI_VERSION
from tests.view.view_data import SYSTEM_PROPS_RESPONSE, PLUGINS_RESPONSE, ROLES_RESPONSE, USERS_RESPONSE
from view.custom_ui_components.main_control_bar import UiMainWindow


TEST_CONFIG_PATH = Path(__file__).with_name("resources") / "application.properties"


class BaseServerTestWithUi:
    @pytest.fixture()
    def available_services_payload(self):
        return None

    @pytest.fixture()
    def context(self, tmp_path):
        # ===== BEFORE =====
        SessionFactory.reset()
        MessageWrapper.id_count = 0

        # Allocate an isolated local port per test to avoid cross-test bind collisions.
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            local_port = s.getsockname()[1]

        config = replace(load_config(TEST_CONFIG_PATH), plugin_path=str(tmp_path / "client-plugins"))
        context = ApplicationContext(use_encryption=False, host="127.0.0.1", port=local_port, config=config)
        yield context
        # ===== AFTER =====
        context.close()
        SessionFactory.reset()

    @pytest.fixture()
    def main_window(self):
        main_window = QtWidgets.QMainWindow()
        yield main_window

    @pytest.fixture()
    def widget(self, context, main_window):
        # ===== BEFORE =====
        widget = UiMainWindow(main_window, context, context.message_container)
        yield widget
        # ===== AFTER =====
        def _dispose(qt_obj):
            if qt_obj is None:
                return
            try:
                qt_obj.close()
            except:
                pass
            try:
                qt_obj.deleteLater()
            except:
                pass

        # Clean up any open windows/dialogs to prevent test pollution
        try:
            if hasattr(widget, 'admin_window') and widget.admin_window is not None:
                _dispose(widget.admin_window)
                widget.admin_window = None
        except:
            pass
        try:
            if hasattr(widget, 'client_window') and widget.client_window is not None:
                _dispose(widget.client_window)
                widget.client_window = None
        except:
            pass
        try:
            if hasattr(widget, 'access_request_form') and widget.access_request_form is not None:
                _dispose(widget.access_request_form)
                widget.access_request_form = None
        except:
            pass
        try:
            if hasattr(widget, 'message_viewer') and widget.message_viewer is not None:
                _dispose(widget.message_viewer)
                widget.message_viewer = None
        except:
            pass
        try:
            if hasattr(widget, 'notif_window') and widget.notif_window is not None:
                _dispose(widget.notif_window)
                widget.notif_window = None
        except:
            pass
        _dispose(widget)
        _dispose(main_window)
        # Process pending events to ensure cleanup is complete
        from PyQt6.QtWidgets import QApplication
        try:
            QApplication.closeAllWindows()
            QApplication.instance().processEvents()
        except:
            pass
        sleep(0.1)

    @pytest.fixture()
    def server_good_logon(self, context, available_services_payload):
        # ===== BEFORE =====
        matcher_response_list = [
            BaseServerTestWithUi.server_version_matcher_response(),
            (MessageMatcherBuilder(False).having("targetAction", "LOGON").build(),
             BaseServerTestWithUi.create_response_message(target_action="LOGON", response_code="OK"))
        ]
        if available_services_payload is not None:
            matcher_response_list.append((
                MessageMatcherBuilder(False).having("targetAction", "GET_AVAILABLE_SERVICES").build(),
                self.create_response_message(
                    target_action="GET_AVAILABLE_SERVICES", payload=available_services_payload)))

        ts = MockServer(Protocol(use_encryption=False))
        ts.startup(context.get_local_session().port, matcher_response_list)
        yield ts
        # ===== AFTER =====
        ts.shutdown()
        sleep(0.1)  # Allow OS to fully release the port

    @pytest.fixture()
    def remote_server_good_logon(self, available_services_payload):
        # ===== BEFORE =====
        matcher_response_list = [
            BaseServerTestWithUi.server_version_matcher_response(),
            (MessageMatcherBuilder(False).having("targetAction", "LOGON").build(),
             BaseServerTestWithUi.create_response_message(target_action="LOGON", response_code="OK"))
        ]
        if available_services_payload is not None:
            matcher_response_list.append((
                MessageMatcherBuilder(False).having("targetAction", "GET_AVAILABLE_SERVICES").build(),
                self.create_response_message(
                    target_action="GET_AVAILABLE_SERVICES", payload=available_services_payload)))

        ts = MockServer(Protocol(use_encryption=False))
        ts.startup(0, matcher_response_list)
        yield ts
        # ===== AFTER =====
        ts.shutdown()
        sleep(0.1)  # Allow OS to fully release the port

    @staticmethod
    def server_version_matcher_response(version=UI_VERSION):
        return (MessageMatcherBuilder(False).having("targetAction", "GET_SERVER_VERSION").build(),
                BaseServerTestWithUi.create_response_message(
                    target_action="GET_SERVER_VERSION", payload='{{"version":"{0}"}}'.format(version)))

    @staticmethod
    def create_response_message(request_id="REQ_MOCKED_1", target_key="127.0.0.1:1234", target_action="",
                                payload="", processing_key="", originator="AdminComponent", response_code="OK",
                                error_message="") -> string:
        template = '{{"originalRequestId":"","requestId":"{rid}","processingKey":"{pk}","originator":"{orig}",' \
                   '"originatorType":0,"targetType":1,"targetKey":"{tk}","targetAction":"{ta}","payloadType":0,' \
                   '"payload":"{pl}","responseCode":"{rc}","errorMessage":"{em}"}}'
        base64_payload = "".encode("utf-8")

        if len(payload) > 0:
            base64_payload = BaseServerTestWithUi.to_base64_string(payload)

        response_string = template.format(rid=request_id, tk=target_key, ta=target_action, pl=base64_payload,
                                          pk=processing_key, orig=originator, rc=response_code, em=error_message)
        return response_string

    @staticmethod
    def to_base64_string(text) -> str:
        text_bytes = text.encode("utf-8")
        base64_bytes = base64.b64encode(text_bytes)
        return base64_bytes.decode("utf-8")

    @staticmethod
    def connect_and_login(qtbot, main_window, widget, context):
        qtbot.addWidget(main_window)
        main_window.show()
        qtbot.waitUntil(lambda: widget.statusbar.currentMessage() == "Phase: connected")
        widget.show_status_window()

    @staticmethod
    def setup_matcher_response(server, action="", request_id="", response_code="OK", payload=""):
        matcher_response_list = [
            (MessageMatcherBuilder(False).having("requestId", request_id).having("targetAction", action).build(),
             BaseServerTestWithUi.create_response_message(
                 request_id=request_id, target_action="GET_GROUP_PROPERTIES", payload=payload,
                 response_code=response_code))]
        server.matcher_response = matcher_response_list

    @staticmethod
    def setup_server_and_login(server, qtbot, main_window, widget, context, action="", request_id="", response_code="OK",
                               payload="", navigate_to_tab=None):
        logon_responses = server.matcher_response
        BaseServerTestWithUi.setup_matcher_response(server, request_id=request_id, action=action, payload=payload,
                                                   response_code=response_code)
        server.matcher_response = logon_responses + server.matcher_response
        BaseServerTestWithUi.connect_and_login(qtbot, main_window, widget, context)

        widget.admin_on_click()
        widget.admin_host.show()
        QApplication.processEvents()
        if request_id:
            qtbot.waitUntil(lambda: BaseServerTestWithUi.__received_response(context, request_id))
            # The listener thread hands the response to the UI via queued signals; let them run.
            qtbot.wait(200)

        if navigate_to_tab is not None:
            widget.admin_window.tab_widget.setCurrentIndex(navigate_to_tab)

    @staticmethod
    def __received_response(context, request_id) -> bool:
        for wrapped in context.message_container.get_messages():
            parsed = wrapped.parsed_message
            if wrapped.is_incoming and isinstance(parsed, dict) and parsed.get("requestId") == request_id:
                return True
        return False

    @staticmethod
    def setup_server_and_all_listeners(server, qtbot, main_window, widget, context, tab_index=None):
        matcher_response_list = [
            (MessageMatcherBuilder(False).having("requestId", "system").having("targetAction",
                                                                               "GET_GROUP_PROPERTIES").build(),
             BaseServerTestWithUi.create_response_message(
                 request_id="system", target_action="GET_GROUP_PROPERTIES", payload=SYSTEM_PROPS_RESPONSE,
                 response_code="OK")),

            (MessageMatcherBuilder(False).having("requestId", "properties").having("targetAction",
                                                                                   "GET_GROUP_PROPERTIES").build(),
             BaseServerTestWithUi.create_response_message(
                 request_id="properties", target_action="GET_GROUP_PROPERTIES", payload=SYSTEM_PROPS_RESPONSE,
                 response_code="OK")),

            (MessageMatcherBuilder(False).having("requestId", "plugins").having("targetAction",
                                                                                "GET_GROUP_PROPERTIES").build(),
             BaseServerTestWithUi.create_response_message(
                 request_id="plugins", target_action="GET_GROUP_PROPERTIES", payload=PLUGINS_RESPONSE,
                 response_code="OK")),

            (MessageMatcherBuilder(False).having("requestId", "roles").having("targetAction",
                                                                              "GET_GROUP_PROPERTIES").build(),
             BaseServerTestWithUi.create_response_message(
                 request_id="roles", target_action="GET_GROUP_PROPERTIES", payload=ROLES_RESPONSE, response_code="OK")),

            (MessageMatcherBuilder(False).having("requestId", "users").having("targetAction",
                                                                              "GET_GROUP_PROPERTIES").build(),
             BaseServerTestWithUi.create_response_message(
                 request_id="users", target_action="GET_GROUP_PROPERTIES", payload=USERS_RESPONSE, response_code="OK")),
        ]
        server.matcher_response = server.matcher_response + matcher_response_list
        BaseServerTestWithUi.connect_and_login(qtbot, main_window, widget, context)

        widget.admin_on_click()
        QApplication.processEvents()
        qtbot.waitUntil(lambda: BaseServerTestWithUi.__admin_tabs_loaded(widget.admin_window))
        # Several tabs request the same group; a late duplicate reply would overwrite a test's later changes.
        qtbot.waitUntil(lambda: BaseServerTestWithUi.__admin_requests_answered(context.message_container))
        qtbot.wait(50)

        if tab_index is not None:
            widget.admin_window.tab_widget.setCurrentIndex(tab_index)

    @staticmethod
    def __admin_requests_answered(message_container) -> bool:
        pending = {}
        for wrapper in message_container.get_messages():
            parsed = wrapper.parsed_message
            if not isinstance(parsed, dict) or parsed.get("targetAction") != "GET_GROUP_PROPERTIES":
                continue
            request_id = parsed.get("requestId")
            pending[request_id] = pending.get(request_id, 0) + (-1 if wrapper.is_incoming else 1)
        return all(count <= 0 for count in pending.values())

    @staticmethod
    def __admin_tabs_loaded(admin_window) -> bool:
        # The mock server answers asynchronously; tests must not inspect tabs before their data arrives.
        tab_widget = admin_window.tab_widget
        for index in range(tab_widget.count()):
            tab = tab_widget.widget(index)
            for data_attribute in ("users", "roles", "plug_ins"):
                if hasattr(tab, data_attribute) and getattr(tab, data_attribute) is None:
                    return False
        return True

    @staticmethod
    def select_grid_cell(qtbot, widget, row, col):
        item = widget.item(row, col)
        rect = widget.visualItemRect(item)
        qtbot.mouseClick(widget.viewport(), qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())

    @staticmethod
    def send_to_client_and_wait(qtbot, server, context, message):
        # Wait until the client has recorded the message so later steps (e.g. searches) don't race its arrival.
        container = context.message_container
        expected = len(container.get_messages()) + 1
        server.send_to_client(message)
        qtbot.waitUntil(lambda: len(container.get_messages()) >= expected)

    @staticmethod
    def select_list_box_item(qtbot, widget, index):
        item = widget.item(index)
        rect = widget.visualItemRect(item)
        qtbot.mouseClick(widget.viewport(), qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())

    @staticmethod
    def verify_listbox(list_widget, expected_elements, starts_with=False):
        assert len(list_widget) == len(expected_elements)
        for i in range(list_widget.count()):
            if starts_with:
                assert list_widget.item(i).text().startswith(expected_elements[i])
            else:
                assert list_widget.item(i).text() == expected_elements[i]
