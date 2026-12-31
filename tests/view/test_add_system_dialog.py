# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import pytest
from pytestqt.qt_compat import qt_api

from view.dialog.add_system_dialog import AddSystemDialog
from view.dialog.update_system_dialog import UpdateSystemDialog
from controller.data_transfer_objects.remote_system_dto import SystemBuilder


@pytest.mark.parametrize("editing", [False, True])
@pytest.mark.parametrize("address", ["localhost", "bbs.example.com:65536", "https://bbs.example.com:1776",
                                     "::1:1776", "[bad::g]:1776", "999.0.0.1:1776"])
def test_remote_site_keeps_dialog_open_for_invalid_host_or_port(qtbot, editing, address):
    dialog = (UpdateSystemDialog(SystemBuilder().with_name("Remote").with_ip_address("localhost:1776").build())
              if editing else AddSystemDialog())
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.name_input.setText("Remote")
    dialog.ip_input.setText(address)
    signal = dialog.update_system_ok if editing else dialog.add_system_ok
    with qtbot.assertNotEmitted(signal):
        qtbot.mouseClick(dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
    assert dialog.address_error.isVisible() and "port" in dialog.address_error.text()
    assert dialog.isVisible()
    dialog.ip_input.setText("[::1]:1776")
    with qtbot.waitSignal(signal, timeout=1000):
        qtbot.mouseClick(dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
    assert not dialog.isVisible()


@pytest.mark.parametrize("editing", [False, True])
def test_remote_login_hint_and_password_visibility(qtbot, editing):
    dialog = (UpdateSystemDialog(SystemBuilder().with_name("Remote")
                                .with_ip_address("localhost:1776")
                                .with_user_id("1000").with_user_name("")
                                .with_password("existing secret").build())
              if editing else AddSystemDialog())
    qtbot.addWidget(dialog)
    dialog.show()
    assert dialog.user_name_input.placeholderText() == "first last"
    assert dialog.user_name_input.text() == ""
    password = dialog.password_input
    assert password.echoMode() == qt_api.QtWidgets.QLineEdit.EchoMode.Password
    password.setText("test secret")
    action = password.visibility_action
    button = next(button for button in password.findChildren(qt_api.QtWidgets.QToolButton)
                  if button.defaultAction() is action)
    assert not action.icon().isNull()
    qtbot.mouseClick(button, qt_api.QtCore.Qt.MouseButton.LeftButton)
    assert password.echoMode() == qt_api.QtWidgets.QLineEdit.EchoMode.Normal
    assert password.displayText() == "test secret"
    assert action.text() == "Hide password"
    qtbot.mouseClick(button, qt_api.QtCore.Qt.MouseButton.LeftButton)
    assert password.echoMode() == qt_api.QtWidgets.QLineEdit.EchoMode.Password
    assert password.text() == "test secret"
    assert password.displayText() != "test secret"
    assert action.text() == "Show password"
    qtbot.mouseClick(button, qt_api.QtCore.Qt.MouseButton.LeftButton)
    dialog.hide()
    dialog.show()
    assert password.echoMode() == qt_api.QtWidgets.QLineEdit.EchoMode.Password
    assert not action.isChecked()


class TestSystemAddWindow:
    ok_pressed = False
    cancel_pressed = False

    @pytest.fixture()
    def dialog(self, qtbot):
        # ===== BEFORE =====
        TestSystemAddWindow.ok_pressed = False
        TestSystemAddWindow.cancel_pressed = False
        dialog = AddSystemDialog()
        qtbot.addWidget(dialog)
        dialog.show()
        dialog.add_system_ok.connect(self.ok)
        dialog.add_system_cancel.connect(self.cancel)
        yield dialog
        # ===== AFTER =====

    def ok(self):
        TestSystemAddWindow.ok_pressed = True

    def cancel(self):
        TestSystemAddWindow.cancel_pressed = True

    def test_add_system_dialog_ok_good_input(self, qtbot, dialog):
        dialog.name_input.setText("Overkill")
        dialog.ip_input.setText("10.01.10.01:308")
        dialog.user_id_input.setText("abc123")
        dialog.user_name_input.setText("Smith")
        dialog.password_input.setText("abc")
        qtbot.mouseClick(dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        qtbot.waitUntil(lambda: TestSystemAddWindow.ok_pressed)
        assert TestSystemAddWindow.cancel_pressed is False

        assert dialog.name_input.text() == "Overkill"
        assert dialog.ip_input.text() == "10.01.10.01:308"
        assert dialog.user_id_input.text() == "abc123"
        assert dialog.user_name_input.text() == "Smith"
        assert dialog.password_input.text() == "abc"

    def test_add_system_dialog_ok_missing_input(self, qtbot, dialog):
        qtbot.mouseClick(dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        assert TestSystemAddWindow.ok_pressed == False
        assert TestSystemAddWindow.cancel_pressed == False

        assert dialog.name_input.text() == ""
        assert dialog.ip_input.text() == ""
        assert dialog.user_id_input.text() == ""
        assert dialog.user_name_input.text() == ""
        assert dialog.password_input.text() == ""

    def test_add_system_dialog_ok_missing_name(self, qtbot, dialog):
        dialog.ip_input.setText("10.01.10.01:308")
        dialog.user_id_input.setText("abc123")
        dialog.user_name_input.setText("Smith")
        dialog.password_input.setText("abc")
        qtbot.mouseClick(dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        assert TestSystemAddWindow.ok_pressed == False
        assert TestSystemAddWindow.cancel_pressed == False

        assert dialog.name_input.text() == ""
        assert dialog.ip_input.text() == "10.01.10.01:308"
        assert dialog.user_id_input.text() == "abc123"
        assert dialog.user_name_input.text() == "Smith"
        assert dialog.password_input.text() == "abc"

    def test_add_system_dialog_ok_missing_ip(self, qtbot, dialog):
        dialog.name_input.setText("Overkill")
        dialog.user_id_input.setText("abc123")
        dialog.user_name_input.setText("Smith")
        dialog.password_input.setText("abc")
        qtbot.mouseClick(dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        assert TestSystemAddWindow.ok_pressed == False
        assert TestSystemAddWindow.cancel_pressed == False

        assert dialog.name_input.text() == "Overkill"
        assert dialog.ip_input.text() == ""
        assert dialog.user_id_input.text() == "abc123"
        assert dialog.user_name_input.text() == "Smith"
        assert dialog.password_input.text() == "abc"

    def test_add_system_dialog_cancel(self, qtbot, dialog):
        dialog.name_input.setText("Overkill")
        dialog.ip_input.setText("10.01.10.01:308")
        dialog.user_id_input.setText("abc123")
        dialog.user_name_input.setText("Smith")
        dialog.password_input.setText("abc")
        qtbot.mouseClick(dialog.cancel_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        assert TestSystemAddWindow.cancel_pressed
        assert TestSystemAddWindow.ok_pressed == False

        assert dialog.name_input.text() == ""
        assert dialog.ip_input.text() == ""
        assert dialog.user_id_input.text() == ""
        assert dialog.user_name_input.text() == ""
        assert dialog.password_input.text() == ""
