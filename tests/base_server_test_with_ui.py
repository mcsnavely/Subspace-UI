import base64
import string
from time import sleep

import pytest
from PyQt5 import QtWidgets
from PyQt5.QtWidgets import qApp
from pytestqt.qt_compat import qt_api

from application_context import ApplicationContext
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.services.messaging.Protocol import Protocol
from tests.tools.mock_server import MockServer
from tests.view.view_data import SYSTEM_PROPS_RESPONSE, PLUGINS_RESPONSE, ROLES_RESPONSE, USERS_RESPONSE
from view.custom_ui_components.main_control_bar import UiMainWindow


class BaseServerTestWithUi:
    @pytest.fixture()
    def context(self):
        # ===== BEFORE =====
        context = ApplicationContext(use_encryption=False)
        yield context
        # ===== AFTER =====
        context.close()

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

    @pytest.fixture()
    def server_good_logon(self):
        # ===== BEFORE =====
        matcher_response_list = [
            (MessageMatcherBuilder(False).having("targetAction", "LOGON").build(),
             BaseServerTestWithUi.create_response_message(target_action="LOGON", response_code="OK"))
        ]

        ts = MockServer(Protocol(use_encryption=False))
        ts.startup(7000, matcher_response_list)
        yield ts
        # ===== AFTER =====
        ts.shutdown()

    @pytest.fixture()
    def remote_server_good_logon(self):
        # ===== BEFORE =====
        matcher_response_list = [
            (MessageMatcherBuilder(False).having("targetAction", "LOGON").build(),
             BaseServerTestWithUi.create_response_message(target_action="LOGON", response_code="OK"))
        ]

        ts = MockServer(Protocol(use_encryption=False))
        ts.startup(800, matcher_response_list)
        yield ts
        # ===== AFTER =====
        ts.shutdown()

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
        qtbot.mouseClick(widget.connect_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitSignal(context.get_controller("main_controller").network_status_model.network_status_model_changed)
        qApp.processEvents()
        #sleep(0.1)
        qtbot.waitUntil(lambda: widget.statusbar.currentMessage() == "Phase: connected")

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
        BaseServerTestWithUi.connect_and_login(qtbot, main_window, widget, context)

        BaseServerTestWithUi.setup_matcher_response(server, request_id=request_id, action=action, payload=payload,
                                                    response_code=response_code)

        qtbot.mouseClick(widget.admin_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qApp.processEvents()

        if navigate_to_tab is not None:
            widget.admin_window.tab_widget.setCurrentIndex(navigate_to_tab)

    @staticmethod
    def setup_server_and_all_listeners(server, qtbot, main_window, widget, context, tab_index=None):
        BaseServerTestWithUi.connect_and_login(qtbot, main_window, widget, context)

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
        server.matcher_response = matcher_response_list

        qtbot.mouseClick(widget.admin_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
        qApp.processEvents()

        if tab_index is not None:
            widget.admin_window.tab_widget.setCurrentIndex(tab_index)

    @staticmethod
    def select_grid_cell(qtbot, widget, row, col):
        item = widget.item(row, col)
        rect = widget.visualItemRect(item)
        qtbot.mouseClick(widget.viewport(), qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())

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
