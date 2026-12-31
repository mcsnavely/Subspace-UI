# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import curses
from unittest.mock import Mock

import pytest

from theme_builder import terminal_app as module
from theme_builder.terminal_app import ThemeBuilderApp, scroll_offset
from tests.theme_builder.conftest import FakeCurses, FakeScreen, keys
from utils.theme_files import COLOR_KEYS, read_active_theme, read_theme

ENTER = 10
ESC = 27
DOWN = curses.KEY_DOWN
UP = curses.KEY_UP


def run_app(workspace, fake_curses, *pressed, size=(30, 110)):
    screen = FakeScreen(keys(*pressed), size)
    application = ThemeBuilderApp(screen, fake_curses, workspace)
    assert application.run() == 0
    assert not screen.keys, "every scripted key should be consumed"
    return application, screen


def select(application_names, name):
    return [DOWN] * application_names.index(name)


def names(workspace):
    return [theme.name for theme in workspace.themes()]


def test_picker_lists_installed_and_built_in_themes_with_preview(workspace, fake_curses):
    application, screen = run_app(workspace, fake_curses, "q")
    text = screen.text()
    assert "Select a theme to edit" in text
    assert "brown                active built-in" in text
    assert "mine" in text and "mine                 built-in" not in text
    assert "SubSpace - Dashboard" in text
    assert fake_curses.pairs, "the preview should allocate theme color pairs"


def test_picker_navigation_wraps_and_previews_each_theme(workspace, fake_curses):
    application, screen = run_app(workspace, fake_curses, UP, "k", DOWN, "j", "j", ESC)
    assert application.picker_index == 1
    assert set(application.preview_cache) == {names(workspace)[-1], names(workspace)[-2],
                                              names(workspace)[0], names(workspace)[1]}


def test_edit_existing_theme_saves_typed_and_adjusted_colors(workspace, fake_curses):
    path = workspace.theme_directory / "mine.properties"
    application, screen = run_app(
        workspace, fake_curses, *select(names(workspace), "mine"), ENTER,
        DOWN, ENTER, [curses.KEY_BACKSPACE] * 7, "#123456", ENTER,
        "R", "g", "B", "B", "s", "q", "q")
    colors = read_theme(path)
    assert colors["window_text"] == "#1a2c66"
    assert application.draft is None
    assert application.themes[application.picker_index].name == "mine"


def test_new_theme_is_based_on_selection_saved_and_activated(workspace, fake_curses, config_path):
    application, screen = run_app(workspace, fake_curses, *select(names(workspace), "aurora"),
                                  "n", "ocean", ENTER, "i", "q", "q")
    saved = read_theme(workspace.theme_directory / "ocean.properties")
    assert saved == workspace.load("aurora")
    assert read_active_theme(config_path) == "ocean"
    assert "# chosen theme" in config_path.read_text()
    assert "ocean" in names(workspace)


@pytest.mark.parametrize("typed, expected", [
    (["bad name", ENTER], "base filename"),
    (["mine", ENTER], "already exists"),
    ([ESC], "cancelled"),
])
def test_new_theme_rejections_keep_the_picker_open(workspace, fake_curses, typed, expected):
    screen = FakeScreen(keys("n", *typed))
    application = ThemeBuilderApp(screen, fake_curses, workspace)
    application.render()
    application.handle_key(screen.getch())
    assert application.draft is None
    assert expected in application.message


def test_save_as_existing_name_asks_before_overwriting(workspace, fake_curses):
    original = read_theme(workspace.theme_directory / "mine.properties")
    application, screen = run_app(
        workspace, fake_curses, *select(names(workspace), "brown"), ENTER,
        "a", [127] * 5, "mine", ENTER, "n",
        "a", ESC,
        "a", [127] * 5, "mine", ENTER, "y", "q", "q")
    assert read_theme(workspace.theme_directory / "mine.properties") == workspace.load("brown")
    assert read_theme(workspace.theme_directory / "mine.properties") != original


def test_saving_a_built_in_theme_creates_an_installed_override(workspace, fake_curses):
    application, screen = run_app(workspace, fake_curses, *select(names(workspace), "light"),
                                  ENTER, "R", "s", "q", "q")
    override = workspace.theme_directory / "light.properties"
    assert override.is_file()
    entry = next(theme for theme in workspace.themes() if theme.name == "light")
    assert not entry.built_in and entry.path == override


def test_unsaved_changes_require_confirmation_and_undo_restores(workspace, fake_curses):
    path = workspace.theme_directory / "mine.properties"
    original = read_theme(path)
    application, screen = run_app(
        workspace, fake_curses, *select(names(workspace), "mine"), ENTER,
        "R", "u", "B", "q", "n", "q", "y", "q")
    assert read_theme(path) == original


def test_undo_restores_selected_color(workspace, fake_curses):
    screen = FakeScreen(keys("e", "R", "u"))
    application = ThemeBuilderApp(screen, fake_curses, workspace)
    for _ in range(3):
        application.handle_key(screen.getch())
    assert not application.draft.dirty


def test_invalid_hex_and_cancelled_edit_leave_color_unchanged(workspace, fake_curses):
    screen = FakeScreen(keys(ENTER, ENTER, "zz", ENTER, ENTER, ESC))
    application = ThemeBuilderApp(screen, fake_curses, workspace)
    application.handle_key(screen.getch())
    before = dict(application.draft.colors)
    application.handle_key(screen.getch())
    assert "expected #RRGGBB" in application.message
    application.handle_key(screen.getch())
    assert application.draft.colors == before


def test_save_and_activation_failures_are_reported(workspace, fake_curses, monkeypatch):
    screen = FakeScreen(keys("e", "s", "i"))
    application = ThemeBuilderApp(screen, fake_curses, workspace)
    application.handle_key(screen.getch())
    monkeypatch.setattr(workspace, "save", Mock(side_effect=PermissionError("read-only")))
    application.handle_key(screen.getch())
    assert "Could not save" in application.message and "read-only" in application.message
    monkeypatch.undo()
    workspace.config_path.unlink()
    application.handle_key(screen.getch())
    assert "Could not activate" in application.message


def test_save_rejects_invalid_names(workspace, fake_curses):
    screen = FakeScreen(keys("e", "a", "x" * 3, "!", ENTER))
    application = ThemeBuilderApp(screen, fake_curses, workspace)
    application.handle_key(screen.getch())
    application.handle_key(screen.getch())
    assert "base filename" in application.message


def test_picker_activation_marks_theme_active(workspace, fake_curses, config_path):
    application, screen = run_app(workspace, fake_curses, *select(names(workspace), "dark"), "i", "q")
    assert read_active_theme(config_path) == "dark"
    assert "dark                 active built-in" in screen.text()
    assert "Restart SubSpace-client" in screen.text()


def test_unreadable_theme_is_reported_and_cannot_be_edited(workspace, fake_curses):
    (workspace.theme_directory / "broken.properties").write_text("[colors]\nwindow = #000000\n")
    order = names(workspace)
    application, screen = run_app(workspace, fake_curses, *select(order, "broken"), ENTER, "n", "q")
    assert application.draft is None
    assert "No preview available." in screen.text()
    assert "Select a valid theme" in application.message


def test_reload_picks_up_new_files(workspace, fake_curses):
    screen = FakeScreen(keys("r"))
    application = ThemeBuilderApp(screen, fake_curses, workspace)
    (workspace.theme_directory / "zzz.properties").write_text(
        (workspace.theme_directory / "mine.properties").read_text())
    application.handle_key(screen.getch())
    assert "zzz" in [theme.name for theme in application.themes]
    assert application.message.startswith("Reloaded")


def test_empty_workspace_still_runs(tmp_path, fake_curses, config_path):
    from theme_builder.workspace import ThemeWorkspace

    empty = ThemeWorkspace(tmp_path / "none", tmp_path / "also-none", config_path)
    application, screen = run_app(empty, fake_curses, ENTER, "i", DOWN, "q")
    assert "No themes found." in screen.text()
    assert "No theme selected." in application.message


def test_help_overlay_toggles_and_any_key_closes_it(workspace, fake_curses):
    screen = FakeScreen(keys("?", "x", "?", "?", "q"))
    application = ThemeBuilderApp(screen, fake_curses, workspace)
    application.handle_key(screen.getch())
    application.render()
    assert "Theme editor" in screen.text()
    application.handle_key(screen.getch())
    assert not application.show_help and application.running
    application.run()
    assert not application.running


def test_small_terminal_asks_for_more_space(workspace, fake_curses):
    application, screen = run_app(workspace, fake_curses, "q", size=(10, 40))
    assert "Enlarge the terminal" in screen.text()


def test_narrow_terminal_toggles_between_list_and_preview(workspace, fake_curses):
    screen = FakeScreen(keys("\t"), size=(24, 70))
    application = ThemeBuilderApp(screen, fake_curses, workspace)
    application.render()
    assert "Select a theme to edit" in screen.text()
    assert "SubSpace - Dashboard" not in screen.text()
    application.handle_key(screen.getch())
    application.render()
    assert "SubSpace - Dashboard" in screen.text()
    application.handle_key(ENTER)
    application.render()
    assert "Editing" not in screen.text().splitlines()[1]
    application.handle_key(ord("\t"))
    application.render()
    assert "window_text" in screen.text()
    assert "Window and panel background" in screen.text()


def test_editor_list_scrolls_to_keep_selection_visible(workspace, fake_curses):
    screen = FakeScreen(size=(16, 110))
    application = ThemeBuilderApp(screen, fake_curses, workspace)
    application.handle_key(ENTER)
    application.handle_key(UP)
    application.render()
    assert application.draft.selected_key == COLOR_KEYS[-1]
    assert "outgoing" in screen.text()
    assert application.editor_offset > 0


def test_monochrome_terminal_without_cursor_support(workspace):
    plain = FakeCurses(has_colors=False)
    application, screen = run_app(workspace, plain, "n", "mono", ENTER, "q", "y", "q")
    assert not plain.pairs
    assert "SubSpace - Dashboard" in screen.text()


@pytest.mark.parametrize("offset, selected, visible, expected", [
    (0, 3, 5, 0), (4, 2, 5, 2), (0, 9, 5, 5), (3, 1, 0, 0),
])
def test_scroll_offset(offset, selected, visible, expected):
    assert scroll_offset(offset, selected, visible) == expected


def test_run_uses_curses_wrapper(workspace, monkeypatch):
    wrapper = Mock(return_value=0)
    monkeypatch.setattr(module.curses, "wrapper", wrapper)
    monkeypatch.delenv("ESCDELAY", raising=False)
    assert module.run(workspace) == 0
    assert module.os.environ["ESCDELAY"] == "25"
    wrapper.assert_called_once()


def test_save_and_activate_does_not_activate_when_save_is_cancelled(workspace, fake_curses, config_path):
    screen = FakeScreen(keys("n", "fresh", ENTER, "i", "n"))
    application = ThemeBuilderApp(screen, fake_curses, workspace)
    application.handle_key(screen.getch())
    (workspace.theme_directory / "fresh.properties").write_text(
        (workspace.theme_directory / "mine.properties").read_text())
    application.handle_key(screen.getch())
    assert application.message == "Save cancelled."
    assert read_active_theme(config_path) == "brown"


def test_prompt_ignores_non_printable_keys(workspace, fake_curses):
    screen = FakeScreen(keys(curses.KEY_LEFT, "ab", curses.KEY_F1, ENTER))
    application = ThemeBuilderApp(screen, fake_curses, workspace)
    assert application.prompt("Name: ") == "ab"


def test_o_activates_the_operating_system_theme(workspace, fake_curses, config_path):
    application, screen = run_app(workspace, fake_curses, "o", "q")
    assert read_active_theme(config_path) == "system"
    assert "Select a theme (active: system)" in screen.text()
    assert application.message == "system is now the active theme. Restart SubSpace-client to apply it."


def test_about_overlay_shows_attribution_and_any_key_closes_it(workspace, fake_curses):
    screen = FakeScreen(keys("?", "A", "x", "q"), (24, 80))
    application = ThemeBuilderApp(screen, fake_curses, workspace)
    application.handle_key(screen.getch())
    application.handle_key(screen.getch())
    assert application.show_about and not application.show_help
    application.render()
    assert "Original author: Michael C Snavely, Sr." in screen.text()
    assert "Press any key to close." in screen.text()
    application.handle_key(screen.getch())
    assert not application.show_about and application.running
    application.run()
    assert not application.running


def test_about_overlay_truncates_on_short_terminals(workspace, fake_curses):
    screen = FakeScreen(keys("A"), (16, 60))
    application = ThemeBuilderApp(screen, fake_curses, workspace)
    application.handle_key(screen.getch())
    application.render()
    assert "…" in screen.text() and "Press any key" not in screen.text()
