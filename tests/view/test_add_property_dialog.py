# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import pytest
from pytestqt.qt_compat import qt_api

from view.dialog.add_property_dialog import AddPropertyDialog


class TestPropertyAddWindow:
    ok_pressed = False
    cancel_pressed = False

    @pytest.fixture()
    def dialog(self, qtbot):
        # ===== BEFORE =====
        TestPropertyAddWindow.ok_pressed = False
        TestPropertyAddWindow.cancel_pressed = False
        dialog = AddPropertyDialog()
        qtbot.addWidget(dialog)
        dialog.show()
        dialog.add_property_ok.connect(self.ok)
        dialog.add_property_cancel.connect(self.cancel)
        yield dialog
        # ===== AFTER =====

    def ok(self):
        TestPropertyAddWindow.ok_pressed = True

    def cancel(self):
        TestPropertyAddWindow.cancel_pressed = True

    def test_add_property_dialog_ok_good_input(self, qtbot, dialog):
        dialog.name_input.setText("test_name")
        dialog.value_input.setText("test value 1")
        qtbot.mouseClick(dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        qtbot.waitUntil(lambda: TestPropertyAddWindow.ok_pressed)
        assert TestPropertyAddWindow.cancel_pressed == False
        assert dialog.name_input.text() == "test_name"
        assert dialog.value_input.text() == "test value 1"

    def test_add_property_dialog_ok_missing_input(self, qtbot, dialog):
        qtbot.mouseClick(dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        assert TestPropertyAddWindow.ok_pressed == False
        assert TestPropertyAddWindow.cancel_pressed == False
        assert dialog.name_input.text() == ""
        assert dialog.value_input.text() == ""

    def test_add_property_dialog_ok_missing_name(self, qtbot, dialog):
        dialog.value_input.setText("test value 1")
        qtbot.mouseClick(dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        assert TestPropertyAddWindow.ok_pressed == False
        assert TestPropertyAddWindow.cancel_pressed == False
        assert dialog.name_input.text() == ""
        assert dialog.value_input.text() == "test value 1"

    def test_add_property_dialog_ok_missing_value(self, qtbot, dialog):
        dialog.name_input.setText("test_name")
        qtbot.mouseClick(dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        assert TestPropertyAddWindow.ok_pressed == False
        assert TestPropertyAddWindow.cancel_pressed == False
        assert dialog.name_input.text() == "test_name"
        assert dialog.value_input.text() == ""

    def test_add_property_dialog_cancel(self, qtbot, dialog):
        dialog.name_input.setText("test_name")
        dialog.value_input.setText("test value 1")
        qtbot.mouseClick(dialog.cancel_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        assert TestPropertyAddWindow.cancel_pressed
        assert TestPropertyAddWindow.ok_pressed == False
        assert dialog.name_input.text() == ""
        assert dialog.value_input.text() == ""
