# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

# import json
# from time import sleep
#
# from PyQt6.QtWidgets import QLineEdit, QPlainTextEdit
# from pytestqt.qt_compat import qt_api
#
# from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
# from tests.base_server_test_with_ui import BaseServerTestWithUi
# from tests.view.view_data import ACCESS_FORM_RESPONSE, ACCESS_FORM_ACCEPTED, ACCESS_FORM_REJECTED
#
#     def test_request_registration_button_sends_form_request(self, qtbot, server_good_logon, widget, main_window, context):
#         TestAccessRequestWidget.connect_and_login(qtbot, main_window, widget, context)
#         qtbot.mouseClick(widget.request_access_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
#         sleep(0.1)
#         access_request_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
#                                                                   .having("targetAction", "REQUEST_REGISTRATION_FORM")
#                                                                   .build())
#         assert len(access_request_messages) == 1
#
#     def test_receive_registration_form_response(self, qtbot, server_good_logon, widget, main_window, context):
#         TestAccessRequestWidget.connect_and_login(qtbot, main_window, widget, context)
#         server_good_logon.send_to_client(ACCESS_FORM_RESPONSE)
#         qtbot.waitUntil(lambda: widget.access_request_form is not None and widget.access_request_form.isActiveWindow())
#
#         assert len(widget.access_request_form.form_fields) == 4
#         assert isinstance(widget.access_request_form.form_fields[0], QLineEdit)
#         assert isinstance(widget.access_request_form.form_fields[1], QLineEdit)
#         assert isinstance(widget.access_request_form.form_fields[2], QLineEdit)
#         assert isinstance(widget.access_request_form.form_fields[3], QPlainTextEdit)
#
#     def test_cancel_registration_form(self, qtbot, server_good_logon, widget, main_window, context):
#         TestAccessRequestWidget.connect_and_login(qtbot, main_window, widget, context)
#         server_good_logon.send_to_client(ACCESS_FORM_RESPONSE)
#         qtbot.waitUntil(lambda: widget.access_request_form is not None and widget.access_request_form.isActiveWindow())
#
#         assert len(widget.access_request_form.form_fields) == 4
#         qtbot.mouseClick(widget.access_request_form.reset_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
#         assert not widget.access_request_form.isVisible()
#
#     def test_submit_registration_form(self, qtbot, server_good_logon, widget, main_window, context):
#         TestAccessRequestWidget.connect_and_login(qtbot, main_window, widget, context)
#         server_good_logon.send_to_client(ACCESS_FORM_RESPONSE)
#         qtbot.waitUntil(lambda: widget.access_request_form is not None and widget.access_request_form.isActiveWindow())
#
#         assert len(widget.access_request_form.form_fields) == 4
#
#         qtbot.keyClicks(widget.access_request_form.form_fields[0], "joe")
#         qtbot.keyClicks(widget.access_request_form.form_fields[1], "schmoe")
#         qtbot.keyClicks(widget.access_request_form.form_fields[2], "jschmoe@gmail.com")
#         qtbot.keyClicks(widget.access_request_form.form_fields[3], "SysOp, please approve my access request!")
#         qtbot.mouseClick(widget.access_request_form.submit_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
#
#         sleep(0.1)
#         submit_message = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
#                                                                   .having("targetAction", "PROCESS_REGISTRATION_FORM")
#                                                                   .build())
#         assert len(submit_message) == 1
#         submit_message = json.loads(submit_message[0])
#         assert 'eyJGb3JtIjp7IkZpZWxkcyI6W3siTmFtZSI6IkZpcnN0IE5hbWUiLCJWYWx1ZSI6ImpvZSIsIlR5cGUiOjEsIlBhdHRlcm4iOiJeW2EtekEtWlxcZFxcLlxcLVxcXyBdKiQifSx7Ik5hbWUiOiJMYXN0IE5hbWUiLCJWYWx1ZSI6InNjaG1vZSIsIlR5cGUiOjEsIlBhdHRlcm4iOiJeW2EtekEtWlxcZFxcLlxcLVxcXyBdKiQifSx7Ik5hbWUiOiJlTWFpbCBBZGRyZXNzIiwiVmFsdWUiOiJqc2NobW9lQGdtYWlsLmNvbSIsIlR5cGUiOjUsIlBhdHRlcm4iOiJeW2EtekEtWlxcZFxcLlxcLVxcX10qW2EtekEtWlxcZFxcLV1AW2EtekEtWlxcZF0rXFwuY29tfGVkdXxhcHB8bmV0JCJ9LHsiTmFtZSI6Ik5vdGUgdG8gU3lzT3AiLCJWYWx1ZSI6IlN5c09wLCBwbGVhc2UgYXBwcm92ZSBteSBhY2Nlc3MgcmVxdWVzdCEiLCJUeXBlIjoyLCJQYXR0ZXJuIjoiXlthLXpBLVpcXGRcXC5cXC1cXF8gXFwhXFwoXFwpXFxeXFwkXFwnQFxcJVxcJlxcKl0qJCJ9XX19' == submit_message["payload"]
#
#     def test_registration_error_response(self, qtbot, server_good_logon, widget, main_window, context):
#         TestAccessRequestWidget.connect_and_login(qtbot, main_window, widget, context)
#         server_good_logon.send_to_client(ACCESS_FORM_RESPONSE)
#         qtbot.waitUntil(lambda: widget.access_request_form is not None and widget.access_request_form.isActiveWindow())
#
#         assert len(widget.access_request_form.form_fields) == 4
#
#         qtbot.keyClicks(widget.access_request_form.form_fields[0], "joe")
#         qtbot.keyClicks(widget.access_request_form.form_fields[1], "schmoe")
#         qtbot.keyClicks(widget.access_request_form.form_fields[2], "jschmoe@gmail.com")
#         qtbot.keyClicks(widget.access_request_form.form_fields[3], "SysOp, please approve my access request!")
#
#         server_good_logon.send_to_client(ACCESS_FORM_REJECTED)
#         qtbot.waitUntil(lambda: widget.access_request_form.form_fields[2].hasFocus())
#         assert widget.access_request_form.isVisible()
#
#     def test_registration_successful_response(self, qtbot, server_good_logon, widget, main_window, context):
#         TestAccessRequestWidget.connect_and_login(qtbot, main_window, widget, context)
#         server_good_logon.send_to_client(ACCESS_FORM_RESPONSE)
#         qtbot.waitUntil(lambda: widget.access_request_form is not None and widget.access_request_form.isActiveWindow())
#
#         assert len(widget.access_request_form.form_fields) == 4
#
#         qtbot.keyClicks(widget.access_request_form.form_fields[0], "joe")
#         qtbot.keyClicks(widget.access_request_form.form_fields[1], "schmoe")
#         qtbot.keyClicks(widget.access_request_form.form_fields[2], "jschmoe@gmail.com")
#         qtbot.keyClicks(widget.access_request_form.form_fields[3], "SysOp, please approve my access request!")
#
#         server_good_logon.send_to_client(ACCESS_FORM_ACCEPTED)
#         qtbot.waitUntil(lambda: not widget.access_request_form.isVisible())
#
