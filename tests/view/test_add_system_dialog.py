import pytest
from pytestqt.qt_compat import qt_api

from view.dialog.add_system_dialog import AddSystemDialog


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

    def test_add_system_dialog_ok_missing_user_id(self, qtbot, dialog):
        dialog.name_input.setText("Overkill")
        dialog.ip_input.setText("10.01.10.01:308")
        dialog.user_name_input.setText("Smith")
        dialog.password_input.setText("abc")
        qtbot.mouseClick(dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        assert TestSystemAddWindow.ok_pressed == False
        assert TestSystemAddWindow.cancel_pressed == False

        assert dialog.name_input.text() == "Overkill"
        assert dialog.ip_input.text() == "10.01.10.01:308"
        assert dialog.user_id_input.text() == ""
        assert dialog.user_name_input.text() == "Smith"
        assert dialog.password_input.text() == "abc"

    def test_add_system_dialog_ok_missing_user_name(self, qtbot, dialog):
        dialog.name_input.setText("Overkill")
        dialog.ip_input.setText("10.01.10.01:308")
        dialog.user_id_input.setText("abc123")
        dialog.password_input.setText("abc")
        qtbot.mouseClick(dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        assert TestSystemAddWindow.ok_pressed == False
        assert TestSystemAddWindow.cancel_pressed == False

        assert dialog.name_input.text() == "Overkill"
        assert dialog.ip_input.text() == "10.01.10.01:308"
        assert dialog.user_id_input.text() == "abc123"
        assert dialog.user_name_input.text() == ""
        assert dialog.password_input.text() == "abc"

    def test_add_system_dialog_ok_missing_password(self, qtbot, dialog):
        dialog.name_input.setText("Overkill")
        dialog.ip_input.setText("10.01.10.01:308")
        dialog.user_id_input.setText("abc123")
        dialog.user_name_input.setText("Smith")
        qtbot.mouseClick(dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        assert TestSystemAddWindow.ok_pressed == False
        assert TestSystemAddWindow.cancel_pressed == False

        assert dialog.name_input.text() == "Overkill"
        assert dialog.ip_input.text() == "10.01.10.01:308"
        assert dialog.user_id_input.text() == "abc123"
        assert dialog.user_name_input.text() == "Smith"
        assert dialog.password_input.text() == ""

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
