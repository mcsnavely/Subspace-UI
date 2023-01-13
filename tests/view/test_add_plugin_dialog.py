import pytest
from pytestqt.qt_compat import qt_api

from view.dialog.add_plugin_dialog import AddPluginDialog


class TestPluginAddWindow:
    ok_pressed = False
    cancel_pressed = False

    @pytest.fixture()
    def dialog(self, qtbot):
        # ===== BEFORE =====
        TestPluginAddWindow.ok_pressed = False
        TestPluginAddWindow.cancel_pressed = False
        dialog = AddPluginDialog()
        qtbot.addWidget(dialog)
        dialog.show()
        dialog.add_plugin_ok.connect(self.ok)
        dialog.add_plugin_cancel.connect(self.cancel)
        yield dialog
        # ===== AFTER =====

    def ok(self):
        TestPluginAddWindow.ok_pressed = True

    def cancel(self):
        TestPluginAddWindow.cancel_pressed = True

    def test_add_plugin_dialog_ok_good_input(self, qtbot, dialog):
        dialog.name_input.setText("Operation Overkill ][")
        dialog.version_input.setText("1.0.1 alpha")
        dialog.key_input.setText("abc123")
        dialog.description_input.setText("Text-based adventure RPG")
        qtbot.mouseClick(dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        qtbot.waitUntil(lambda: TestPluginAddWindow.ok_pressed)
        assert TestPluginAddWindow.cancel_pressed == False

        assert dialog.name_input.text() == "Operation Overkill ]["
        assert dialog.version_input.text() == "1.0.1 alpha"
        assert dialog.key_input.text() == "abc123"
        assert dialog.description_input.text() == "Text-based adventure RPG"

    def test_add_plugin_dialog_ok_missing_input(self, qtbot, dialog):
        qtbot.mouseClick(dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        assert TestPluginAddWindow.ok_pressed == False
        assert TestPluginAddWindow.cancel_pressed == False

        assert dialog.name_input.text() == ""
        assert dialog.version_input.text() == ""
        assert dialog.key_input.text() == ""
        assert dialog.description_input.text() == ""

    def test_add_plugin_dialog_ok_missing_name(self, qtbot, dialog):
        dialog.version_input.setText("1.0.1 alpha")
        dialog.key_input.setText("abc123")
        dialog.description_input.setText("Text-based adventure RPG")
        qtbot.mouseClick(dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        assert TestPluginAddWindow.ok_pressed == False
        assert TestPluginAddWindow.cancel_pressed == False

        assert dialog.name_input.text() == ""
        assert dialog.version_input.text() == "1.0.1 alpha"
        assert dialog.key_input.text() == "abc123"
        assert dialog.description_input.text() == "Text-based adventure RPG"

    def test_add_plugin_dialog_ok_missing_version(self, qtbot, dialog):
        dialog.name_input.setText("Operation Overkill ][")
        dialog.key_input.setText("abc123")
        dialog.description_input.setText("Text-based adventure RPG")
        qtbot.mouseClick(dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        assert TestPluginAddWindow.ok_pressed == False
        assert TestPluginAddWindow.cancel_pressed == False

        assert dialog.name_input.text() == "Operation Overkill ]["
        assert dialog.version_input.text() == ""
        assert dialog.key_input.text() == "abc123"
        assert dialog.description_input.text() == "Text-based adventure RPG"

    def test_add_plugin_dialog_ok_missing_key(self, qtbot, dialog):
        dialog.name_input.setText("Operation Overkill ][")
        dialog.version_input.setText("1.0.1 alpha")
        dialog.description_input.setText("Text-based adventure RPG")
        qtbot.mouseClick(dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        assert TestPluginAddWindow.ok_pressed == False
        assert TestPluginAddWindow.cancel_pressed == False

        assert dialog.name_input.text() == "Operation Overkill ]["
        assert dialog.version_input.text() == "1.0.1 alpha"
        assert dialog.key_input.text() == ""
        assert dialog.description_input.text() == "Text-based adventure RPG"

    def test_add_plugin_dialog_ok_missing_description(self, qtbot, dialog):
        dialog.name_input.setText("Operation Overkill ][")
        dialog.version_input.setText("1.0.1 alpha")
        dialog.key_input.setText("abc123")
        qtbot.mouseClick(dialog.ok_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        assert TestPluginAddWindow.ok_pressed == False
        assert TestPluginAddWindow.cancel_pressed == False

        assert dialog.name_input.text() == "Operation Overkill ]["
        assert dialog.version_input.text() == "1.0.1 alpha"
        assert dialog.key_input.text() == "abc123"
        assert dialog.description_input.text() == ""

    def test_add_plugin_dialog_cancel(self, qtbot, dialog):
        dialog.name_input.setText("Operation Overkill ][")
        dialog.version_input.setText("1.0.1 alpha")
        dialog.key_input.setText("abc123")
        dialog.description_input.setText("Text-based adventure RPG")
        qtbot.mouseClick(dialog.cancel_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        assert TestPluginAddWindow.cancel_pressed
        assert TestPluginAddWindow.ok_pressed == False

        assert dialog.name_input.text() == ""
        assert dialog.version_input.text() == ""
        assert dialog.key_input.text() == ""
        assert dialog.description_input.text() == ""
