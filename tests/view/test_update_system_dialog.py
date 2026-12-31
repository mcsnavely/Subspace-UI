# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import pytest
from pytestqt.qt_compat import qt_api

from controller.data_transfer_objects.remote_system_dto import SystemBuilder
from view.dialog.update_system_dialog import UpdateSystemDialog


class TestSystemUpdateWindow:
    ok_pressed = False
    cancel_pressed = False

    @pytest.fixture()
    def dialog(self, qtbot):
        # ===== BEFORE =====
        TestSystemUpdateWindow.ok_pressed = False
        TestSystemUpdateWindow.cancel_pressed = False

        system = SystemBuilder() \
            .with_id("25") \
            .with_name("Old System") \
            .with_ip_address("localhost:1776") \
            .with_remote_login_id("26") \
            .with_user_id("user_10") \
            .with_user_name("Anonymous Mouse") \
            .with_password("abc") \
            .build()

        dialog = UpdateSystemDialog(system)
        qtbot.addWidget(dialog)
        dialog.show()
        dialog.update_system_ok.connect(self.ok)
        dialog.update_system_cancel.connect(self.cancel)
        yield dialog
        # ===== AFTER =====

    def ok(self):
        TestSystemUpdateWindow.ok_pressed = True

    def cancel(self):
        TestSystemUpdateWindow.cancel_pressed = True

    def test_update_system_dialog_ok_good_input(self, qtbot, dialog):
        dialog.name_input.setText("Overkill")
        dialog.ip_input.setText("10.01.10.01:308")
        dialog.user_id_input.setText("abc123")
        dialog.user_name_input.setText("Smith")
        dialog.password_input.setText("abc")
        qtbot.mouseClick(dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        qtbot.waitUntil(lambda: TestSystemUpdateWindow.ok_pressed)
        assert TestSystemUpdateWindow.cancel_pressed is False

        assert dialog.name_input.text() == "Overkill"
        assert dialog.ip_input.text() == "10.01.10.01:308"
        assert dialog.user_id_input.text() == "abc123"
        assert dialog.user_name_input.text() == "Smith"
        assert dialog.password_input.text() == "abc"

    def test_update_system_dialog_ok_missing_input(self, qtbot, dialog):
        qtbot.mouseClick(dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        assert TestSystemUpdateWindow.ok_pressed is False
        assert TestSystemUpdateWindow.cancel_pressed is False

        assert dialog.name_input.text() == "Old System"
        assert dialog.ip_input.text() == "localhost:1776"
        assert dialog.user_id_input.text() == "user_10"
        assert dialog.user_name_input.text() == "Anonymous Mouse"
        assert dialog.password_input.text() == "abc"

    def test_update_system_dialog_ok_missing_name(self, qtbot, dialog):
        dialog.ip_input.setText("10.01.10.01:308")
        dialog.user_id_input.setText("abc123")
        dialog.user_name_input.setText("Smith")
        dialog.password_input.setText("abc")
        qtbot.mouseClick(dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        assert TestSystemUpdateWindow.ok_pressed is True
        assert TestSystemUpdateWindow.cancel_pressed is False

        assert dialog.name_input.text() == "Old System"
        assert dialog.ip_input.text() == "10.01.10.01:308"
        assert dialog.user_id_input.text() == "abc123"
        assert dialog.user_name_input.text() == "Smith"
        assert dialog.password_input.text() == "abc"

    def test_update_system_dialog_ok_missing_ip(self, qtbot, dialog):
        dialog.name_input.setText("Overkill")
        dialog.user_id_input.setText("abc123")
        dialog.user_name_input.setText("Smith")
        dialog.password_input.setText("abc")
        qtbot.mouseClick(dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        assert TestSystemUpdateWindow.ok_pressed is True
        assert TestSystemUpdateWindow.cancel_pressed is False

        assert dialog.name_input.text() == "Overkill"
        assert dialog.ip_input.text() == "localhost:1776"
        assert dialog.user_id_input.text() == "abc123"
        assert dialog.user_name_input.text() == "Smith"
        assert dialog.password_input.text() == "abc"

    def test_update_system_dialog_ok_missing_user_id(self, qtbot, dialog):
        dialog.name_input.setText("Overkill")
        dialog.ip_input.setText("10.01.10.01:308")
        dialog.user_name_input.setText("Smith")
        dialog.password_input.setText("abc")
        qtbot.mouseClick(dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        assert TestSystemUpdateWindow.ok_pressed is True
        assert TestSystemUpdateWindow.cancel_pressed is False

        assert dialog.name_input.text() == "Overkill"
        assert dialog.ip_input.text() == "10.01.10.01:308"
        assert dialog.user_id_input.text() == "user_10"
        assert dialog.user_name_input.text() == "Smith"
        assert dialog.password_input.text() == "abc"

    def test_update_system_dialog_ok_missing_user_name(self, qtbot, dialog):
        dialog.name_input.setText("Overkill")
        dialog.ip_input.setText("10.01.10.01:308")
        dialog.user_id_input.setText("abc123")
        dialog.password_input.setText("abc")
        qtbot.mouseClick(dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        assert TestSystemUpdateWindow.ok_pressed is True
        assert TestSystemUpdateWindow.cancel_pressed is False

        assert dialog.name_input.text() == "Overkill"
        assert dialog.ip_input.text() == "10.01.10.01:308"
        assert dialog.user_id_input.text() == "abc123"
        assert dialog.user_name_input.text() == "Anonymous Mouse"
        assert dialog.password_input.text() == "abc"

    def test_update_system_dialog_ok_missing_password(self, qtbot, dialog):
        dialog.name_input.setText("Overkill")
        dialog.ip_input.setText("10.01.10.01:308")
        dialog.user_id_input.setText("abc123")
        dialog.user_name_input.setText("Smith")
        qtbot.mouseClick(dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        assert TestSystemUpdateWindow.ok_pressed is True
        assert TestSystemUpdateWindow.cancel_pressed is False

        assert dialog.name_input.text() == "Overkill"
        assert dialog.ip_input.text() == "10.01.10.01:308"
        assert dialog.user_id_input.text() == "abc123"
        assert dialog.user_name_input.text() == "Smith"
        assert dialog.password_input.text() == "abc"

    def test_update_system_dialog_cancel(self, qtbot, dialog):
        dialog.name_input.setText("Overkill")
        dialog.ip_input.setText("10.01.10.01:308")
        dialog.user_id_input.setText("abc123")
        dialog.user_name_input.setText("Smith")
        dialog.password_input.setText("abc")
        qtbot.mouseClick(dialog.cancel_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        assert TestSystemUpdateWindow.cancel_pressed
        assert TestSystemUpdateWindow.ok_pressed is False

        assert dialog.name_input.text() == ""
        assert dialog.ip_input.text() == ""
        assert dialog.user_id_input.text() == ""
        assert dialog.user_name_input.text() == ""
        assert dialog.password_input.text() == ""
