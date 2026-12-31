# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

"""Exercises the theme-builder's GUI workflow without starting a server."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QInputDialog

from utils.color_scheme import load_color_scheme
from utils.theme_files import (BUNDLED_THEME_DIRECTORY, COLOR_KEYS, load_theme,
                               read_active_theme, read_theme)


def test_user_creates_edits_saves_and_activates_a_theme(
        workspace, config_path, qtbot, monkeypatch):
    from theme_builder.app import ThemeBuilderWindow

    window = ThemeBuilderWindow(workspace)
    qtbot.addWidget(window)
    window.show()
    monkeypatch.setattr(QInputDialog, "getText", lambda *args, **kwargs: ("ocean", True))

    qtbot.mouseClick(window.new_button, Qt.MouseButton.LeftButton)
    window.color_list.setCurrentRow(COLOR_KEYS.index("window_text"))
    window.color_edit.setText("#123456")
    window.color_edit.editingFinished.emit()
    qtbot.mouseClick(window.save_button, Qt.MouseButton.LeftButton)
    qtbot.mouseClick(window.activate_button, Qt.MouseButton.LeftButton)

    base = load_theme("aurora", (BUNDLED_THEME_DIRECTORY,))
    saved = read_theme(workspace.theme_directory / "ocean.properties")
    assert saved == dict(base, window_text="#123456")
    assert read_active_theme(config_path) == "ocean"
    assert "# chosen theme" in config_path.read_text()
    assert load_color_scheme("ocean", workspace.theme_directory)["window_text"].name() == "#123456"
    assert "Restart SubSpace-client" in window.statusBar().currentMessage()
