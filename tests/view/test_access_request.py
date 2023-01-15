import importlib
from time import sleep

from flaky import flaky
from pytestqt.qt_compat import qt_api

from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from tests.base_server_test_with_ui import BaseServerTestWithUi
from tests.view.view_data import ACCESS_FORM_RESPONSE

YELLOW = "#ffff00"


class TestAccessRequestWidget(BaseServerTestWithUi):

    # def test_delete_notification_button(self, qtbot, server_good_logon, widget, main_window, context):
    #     TestAccessRequestWidget.connect_and_login(qtbot, main_window, widget, context)
    #
    #     server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
    #         request_id="EventDispatchComponent10", processing_key="no_reply", originator="EventDispatchComponent",
    #         target_action="send", payload=NOTIFICATION_EVENT_3, response_code=0))
    #     qtbot.waitUntil(
    #         lambda: widget.notification_button.palette().color(QtGui.QPalette.ButtonText).name() == YELLOW)
    #
    #     qtbot.mouseClick(widget.notification_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
    #     qtbot.waitUntil(lambda: len(widget.notif_window.notif_list) == 2)
    #     TestAccessRequestWidget.verify_listbox(widget.notif_window.notif_list, ["Test Subject", "* Access Request"])
    #
    #     size_before = len(server_good_logon.get_received_messages())
    #     TestAccessRequestWidget.select_list_box_item(qtbot, widget.notif_window.notif_list, 0)
    #     qtbot.mouseClick(widget.notif_window.delete_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
    #     qtbot.waitUntil(lambda: len(server_good_logon.get_received_messages()) > size_before)
    #     delete_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
    #                                                               .having("targetAction", "DELETE_USER_NOTIFICATION")
    #                                                               .build())
    #     assert widget.notif_window.text_area.toPlainText() == "Hello World!"
    #     assert len(delete_messages) == 1
    #     delete_message = json.loads(delete_messages[0])
    #     delete_payload = base64.b64decode(delete_message["payload"])
    #     delete_payload = delete_payload.decode("utf-8")
    #     delete_payload = json.loads(delete_payload)
    #
    #     assert delete_payload["Id"] == "1"
    #     assert delete_payload["ToUserId"] == "8"

    def test_request_registration_button_sends_form_request(self, qtbot, server_good_logon, widget, main_window, context):
        TestAccessRequestWidget.connect_and_login(qtbot, main_window, widget, context)
        qtbot.mouseClick(widget.request_access_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
        sleep(0.1)
        access_request_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                                  .having("targetAction", "REQUEST_REGISTRATION_FORM")
                                                                  .build())
        assert len(access_request_messages) == 1

    # todo: finish me
    @flaky(max_runs=3)
    def test_receive_registration_form_response(self, qtbot, server_good_logon, widget, main_window, context):
        TestAccessRequestWidget.connect_and_login(qtbot, main_window, widget, context)
        server_good_logon.send_to_client(ACCESS_FORM_RESPONSE)
        # qtbot.waitUntil(lambda: widget.access_request_form is not None)
        qtbot.waitUntil(lambda: widget.access_request_form is not None and widget.access_request_form.isActiveWindow())

        #sleep(7)

