import base64
import string

import pytest
from PyQt5 import QtWidgets

from ApplicationContext import ApplicationContext
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.services.messaging.Protocol import Protocol
from main_control_bar import UiMainWindow
from tests.tools.MockServer import MockServer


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
        widget = UiMainWindow(main_window, context)
        yield widget
        # ===== AFTER =====

    @pytest.fixture()
    def server_good_logon(self):
        # ===== BEFORE =====
        matcher_response_list = [
            (MessageMatcherBuilder(False).having("targetAction", "LOGON").build(),
             BaseServerTestWithUi.create_response_message(target_action="LOGON", response_code=0))
        ]

        ts = MockServer(Protocol(use_encryption=False))
        ts.startup(700, matcher_response_list)
        yield ts
        # ===== AFTER =====
        ts.shutdown()

    @staticmethod
    def create_response_message(request_id="REQ_MOCKED_1", target_key="127.0.0.1:1234", target_action="",
                                payload="", processing_key="", originator="AdminComponent", response_code=0, error_message="") -> string:
        template = '{{"originalRequestId":"","requestId":"{rid}","processingKey":"{pk}","originator":"{orig}",' \
                   '"originatorType":0,"targetType":1,"targetKey":"{tk}","targetAction":"{ta}","payLoadType":0,' \
                   '"payload":"{pl}","responseCode":{rc},"errorMessage":"{em}"}}'
        base64_payload = "".encode("utf-8")

        if len(payload) > 0:
            base64_payload = BaseServerTestWithUi.to_base64_string(payload)

        response_string = template.format(rid=request_id, tk=target_key, ta=target_action, pl=base64_payload,
                                          pk=processing_key, orig=originator, rc=response_code, em=error_message)
        return response_string

    @staticmethod
    def to_base64_string(text) -> string:
        text_bytes = text.encode("utf-8")
        base64_bytes = base64.b64encode(text_bytes)
        return base64_bytes.decode("utf-8")

