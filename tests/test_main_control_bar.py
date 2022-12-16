import base64
import string

from PyQt5 import QtWidgets
from PyQt5.QtWidgets import qApp
from pytestqt.qt_compat import qt_api

from ApplicationRegistry import ApplicationRegistry
from main_control_bar import UiMainWindow
from messaging.MessageMatcher import MessageMatcherBuilder
from messaging.Protocol import Protocol
from tests.tools.MockServer import MockServer


def to_base64_string(text) -> string:
    text_bytes = text.encode("utf-8")
    base64_bytes = base64.b64encode(text_bytes)
    return base64_bytes.decode("utf-8")


def create_response_message(request_id="REQ_MOCKED_1", target_key="127.0.0.1:1234", target_action="",
                            payload="", response_code=0, error_message="") -> string:
    template = '{{"originalRequestId":"","requestId":"{rid}","processingKey":"","originator":"AdminComponent",' \
               '"originatorType":0,"targetType":1,"targetKey":"{tk}","targetAction":"{ta}","payLoadType":0,' \
               '"payload":"{pl}","responseCode":{rc},"errorMessage":"{em}"}}'
    base64_payload = "".encode("utf-8")

    if len(payload) > 0:
        base64_payload = to_base64_string(payload)

    response_string = template.format(rid=request_id, tk=target_key, ta=target_action, pl=base64_payload,
                                      rc=response_code, em=error_message)
    return response_string


def start_server(matcher_response_list) -> MockServer:
    ts = MockServer(Protocol(use_encryption=False))
    ts.startup(700, matcher_response_list)
    return ts


def test_logon(qtbot):
    matcher_response_list = [
        (MessageMatcherBuilder(False).having("targetAction", "LOGON").build(),
         create_response_message(target_action="LOGON", response_code=0))
    ]
    server = start_server(matcher_response_list)

    try:
        ApplicationRegistry()
        assert ApplicationRegistry.get_instance() is not None

        main_window = QtWidgets.QMainWindow()
        widget = UiMainWindow(main_window)
        qtbot.addWidget(main_window)
        main_window.show()
        qtbot.mouseClick(widget.connect_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitSignal(ApplicationRegistry.get_instance().get_service("network_service").ready_status_changed)
        qApp.processEvents()
        assert widget.statusbar.currentMessage() == "Phase: connected"

    finally:
        # CLIENT SOCKET MUST CLOSE FIRST OR IT WILL HANG FOREVER
        ApplicationRegistry.get_instance().close()
        server.shutdown()


def test_logon_and_shutdown(qtbot):
    matcher_response_list = [
        (MessageMatcherBuilder(False).having("targetAction", "LOGON").build(),
         create_response_message(target_action="LOGON", response_code=0))
    ]
    server = start_server(matcher_response_list)

    try:
        ApplicationRegistry()
        assert ApplicationRegistry.get_instance() is not None

        main_window = QtWidgets.QMainWindow()
        widget = UiMainWindow(main_window)
        qtbot.addWidget(main_window)
        main_window.show()
        qtbot.mouseClick(widget.connect_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitSignal(ApplicationRegistry.get_instance().get_service("network_service").ready_status_changed)
        qApp.processEvents()
        assert widget.statusbar.currentMessage() == "Phase: connected"
        qtbot.mouseClick(widget.shutdown_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        assert widget.statusbar.currentMessage() == "Phase: not connected"

    finally:
        # CLIENT SOCKET MUST CLOSE FIRST OR IT WILL HANG FOREVER
        ApplicationRegistry.get_instance().close()
        server.shutdown()
