# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from unittest.mock import Mock

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QColorDialog, QMessageBox

from theme_builder.app import ThemeBuilderWindow
from utils.theme_files import COLOR_KEYS, read_theme


def create_window(workspace, qtbot):
    window = ThemeBuilderWindow(workspace)
    qtbot.addWidget(window)
    window.show()
    window._confirm_discard = lambda: True
    return window


def test_window_lists_themes_and_displays_all_theme_colors(workspace, qtbot):
    window = create_window(workspace, qtbot)

    assert window.theme_combo.count() == len(workspace.themes())
    assert window.color_list.count() == len(COLOR_KEYS)
    assert window.preview.colors == window.draft.colors
    for key in COLOR_KEYS:
        assert window.draft.colors[key] in window.preview.styleSheet()


def test_color_picker_updates_draft_swatch_and_preview(workspace, qtbot, monkeypatch):
    window = create_window(workspace, qtbot)
    selected_row = COLOR_KEYS.index("window_text")
    window.color_list.setCurrentRow(selected_row)
    monkeypatch.setattr(QColorDialog, "getColor", lambda *args, **kwargs: QColor("#123456"))

    qtbot.mouseClick(window.choose_color_button, Qt.MouseButton.LeftButton)

    assert window.draft.colors["window_text"] == "#123456"
    assert window.color_edit.text() == "#123456"
    assert "#123456" in window.preview.styleSheet()
    assert window.draft.dirty


def test_invalid_hex_keeps_previous_color_and_reports_error(workspace, qtbot):
    window = create_window(workspace, qtbot)
    original = window.draft.colors[window.draft.selected_key]
    window.color_edit.setText("not-a-color")

    window.color_edit.editingFinished.emit()

    assert window.draft.colors[window.draft.selected_key] == original
    assert window.color_edit.text() == original
    assert "Invalid color" in window.statusBar().currentMessage()


def test_reset_color_restores_saved_value(workspace, qtbot):
    window = create_window(workspace, qtbot)
    key = window.draft.selected_key
    original = window.draft.colors[key]
    window._set_color("#123456")

    qtbot.mouseClick(window.reset_color_button, Qt.MouseButton.LeftButton)

    assert window.draft.colors[key] == original
    assert not window.draft.dirty


def test_new_theme_rejects_invalid_and_existing_names(workspace, qtbot):
    window = create_window(workspace, qtbot)
    original_name = window.draft.name

    window.create_theme("bad name")
    assert "base filename" in window.statusBar().currentMessage()
    assert window.draft.name == original_name

    window.create_theme("mine")
    assert "already exists" in window.statusBar().currentMessage()
    assert window.draft.name == original_name

    window.create_theme("ocean")
    assert window.draft.name == "ocean"
    assert window.draft.dirty


def test_save_as_requires_confirmation_before_overwriting(workspace, qtbot, monkeypatch):
    window = create_window(workspace, qtbot)
    original = read_theme(workspace.theme_directory / "mine.properties")
    window._set_color("#123456")
    question = Mock(return_value=QMessageBox.StandardButton.No)
    monkeypatch.setattr(QMessageBox, "question", question)

    assert not window.save_theme_as("mine")
    assert read_theme(workspace.theme_directory / "mine.properties") == original

    question.return_value = QMessageBox.StandardButton.Yes
    assert window.save_theme_as("mine")
    assert read_theme(workspace.theme_directory / "mine.properties")["window"] == "#123456"


def test_discard_prompt_can_cancel_theme_switch(workspace, qtbot, monkeypatch):
    window = create_window(workspace, qtbot)
    current_name = window.current_name
    window._set_color("#123456")
    monkeypatch.setattr(
        window, "_confirm_discard", lambda: ThemeBuilderWindow._confirm_discard(window))
    monkeypatch.setattr(QMessageBox, "question", Mock(return_value=QMessageBox.StandardButton.Cancel))

    window.theme_combo.setCurrentIndex(window.theme_combo.findData("brown"))

    assert window.current_name == current_name
    assert window.theme_combo.currentData() == current_name
    assert window.draft.colors[window.draft.selected_key] == "#123456"


def test_invalid_theme_load_is_reported(workspace, qtbot):
    (workspace.theme_directory / "broken.properties").write_text("[colors]\nwindow = #000000\n")
    window = create_window(workspace, qtbot)

    window.theme_combo.setCurrentIndex(window.theme_combo.findData("broken"))

    assert window.draft is None
    assert "Cannot load broken" in window.statusBar().currentMessage()


def test_activation_failure_is_shown_to_the_user(workspace, qtbot, monkeypatch):
    window = create_window(workspace, qtbot)
    monkeypatch.setattr(workspace, "activate", Mock(side_effect=PermissionError("read-only")))

    assert not window.activate_theme()
    assert "Could not activate" in window.statusBar().currentMessage()
    assert "read-only" in window.statusBar().currentMessage()


def test_activation_does_not_overwrite_a_new_theme_without_confirmation(
        workspace, qtbot, monkeypatch, config_path):
    window = create_window(workspace, qtbot)
    window.create_theme("ocean")
    (workspace.theme_directory / "ocean.properties").write_text(
        (workspace.theme_directory / "mine.properties").read_text())
    monkeypatch.setattr(QMessageBox, "question", Mock(return_value=QMessageBox.StandardButton.No))

    assert not window.activate_theme()
    assert "Save cancelled" in window.statusBar().currentMessage()
    assert window.workspace.active_theme() == "brown"


def test_save_failure_is_shown_to_the_user(workspace, qtbot, monkeypatch):
    window = create_window(workspace, qtbot)
    window._set_color("#123456")
    monkeypatch.setattr(workspace, "save", Mock(side_effect=PermissionError("read-only")))

    qtbot.mouseClick(window.save_button, Qt.MouseButton.LeftButton)

    assert "Could not save" in window.statusBar().currentMessage()
    assert "read-only" in window.statusBar().currentMessage()


def test_use_system_theme_activates_the_operating_system_look(workspace, qtbot, config_path):
    window = create_window(workspace, qtbot)
    assert window.system_theme_button.isEnabled()

    qtbot.mouseClick(window.system_theme_button, Qt.MouseButton.LeftButton)

    assert workspace.active_theme() == "system"
    assert window.active_label.text() == "Active theme: system (follows the operating system)"
    assert not window.system_theme_button.isEnabled()
    assert "Restart SubSpace-client" in window.statusBar().currentMessage()
    assert window.draft is not None


def test_use_system_theme_failure_is_shown_to_the_user(workspace, qtbot, monkeypatch):
    window = create_window(workspace, qtbot)
    monkeypatch.setattr(workspace, "activate", Mock(side_effect=PermissionError("read-only")))

    assert not window.use_system_theme()
    assert "Could not use the system theme: read-only" in window.statusBar().currentMessage()
    assert workspace.active_theme() == "brown"


def test_help_menu_offers_about(workspace, qtbot):
    window = create_window(workspace, qtbot)
    assert window.about_action.text() == "About SubSpace Theme Builder"
    assert window.menuBar().actions()
