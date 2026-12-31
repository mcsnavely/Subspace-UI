# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

"""Interactive curses screens: the theme picker and the theme editor."""
from configparser import Error as ConfigError
import curses
import logging
import os
import textwrap

from config import SYSTEM_COLOR_SCHEME
from theme_builder.preview import PREVIEW_WIDTH, draw_preview
from theme_builder.terminal_colors import TerminalPalette, contrast_text
from theme_builder.workspace import ThemeDraft
from utils.legal_notice import about_lines
from utils.theme_files import COLOR_DESCRIPTIONS, COLOR_KEYS, validate_theme_name
from utils.version import UI_VERSION


logger = logging.getLogger(__name__)
LIST_WIDTH = 38
MIN_WIDTH = 60
MIN_HEIGHT = 16
CHANNEL_STEP = 8
MAX_INPUT = 40
ENTER_KEYS = (10, 13, curses.KEY_ENTER)
BACKSPACE_KEYS = (8, 127, curses.KEY_BACKSPACE)
ESCAPE = 27
UP_KEYS = (curses.KEY_UP, ord("k"))
DOWN_KEYS = (curses.KEY_DOWN, ord("j"))
CHANNEL_KEYS = {
    ord("r"): ("red", -CHANNEL_STEP), ord("R"): ("red", CHANNEL_STEP),
    ord("g"): ("green", -CHANNEL_STEP), ord("G"): ("green", CHANNEL_STEP),
    ord("b"): ("blue", -CHANNEL_STEP), ord("B"): ("blue", CHANNEL_STEP),
}
PICKER_HINTS = "Up/Down select  Enter edit  n new  i activate  o OS theme  r reload  Tab preview  ? help  q quit"
EDITOR_HINTS = "Enter set hex  r/R g/G b/B -/+  u undo  s save  a save as  i save+activate  ? help  q back"
HELP_LINES = (
    "Theme list",
    "  Up/Down, j/k  Select a theme (the preview follows)",
    "  Enter, e      Edit the selected theme",
    "  n             New theme based on the selected theme",
    "  i             Activate the selected theme in the client",
    "  o             Use the operating system's look and colors in the client",
    "  r             Reload themes from disk",
    "  q, Esc        Quit",
    "Theme editor",
    "  Up/Down, j/k  Select a color; its preview uses are underlined",
    "  Enter, e      Type a #RRGGBB value",
    "  r/R g/G b/B   Decrease/increase red, green or blue by 8",
    "  u             Undo changes to the selected color",
    "  s / a         Save / save under a new name",
    "  i             Save, then activate in the client",
    "  q, Esc        Return to the theme list",
    "Anywhere: Tab toggles list/preview on narrow terminals; A shows About; ? closes help",
)
ABOUT_LINES = tuple(about_lines("SubSpace Theme Builder", UI_VERSION,
                                "Builds, edits and installs SubSpace client color themes."))


def scroll_offset(offset, selected, visible):
    """Keep the selected row inside a scrolled list window."""
    if visible <= 0:
        return 0
    if selected < offset:
        return selected
    if selected >= offset + visible:
        return selected - visible + 1
    return offset


class ThemeBuilderApp:
    def __init__(self, screen, curses_module, workspace):
        self.screen = screen
        self.curses = curses_module
        self.workspace = workspace
        self.palette = TerminalPalette(curses_module)
        self.themes = []
        self.active = None
        self.picker_index = 0
        self.picker_offset = 0
        self.editor_offset = 0
        self.preview_cache = {}
        self.draft = None
        self.message = ""
        self.prompt_text = None
        self.show_preview = False
        self.show_help = False
        self.show_about = False
        self.running = True
        self.reload_themes()

    def run(self):
        logger.info("Theme builder started for %s.", self.workspace.theme_directory)
        self._set_cursor(0)
        self.screen.keypad(True)
        while self.running:
            self.render()
            self.handle_key(self.screen.getch())
        logger.info("Theme builder closed.")
        return 0

    # Theme list --------------------------------------------------------

    def reload_themes(self, select=None):
        self.themes = self.workspace.themes()
        self.active = self.workspace.active_theme()
        self.preview_cache.clear()
        names = [theme.name for theme in self.themes]
        if select in names:
            self.picker_index = names.index(select)
        self.picker_index = max(0, min(self.picker_index, len(self.themes) - 1))

    @property
    def selected_theme(self):
        return self.themes[self.picker_index] if self.themes else None

    def picker_colors(self):
        theme = self.selected_theme
        if theme is None:
            return None
        if theme.name not in self.preview_cache:
            try:
                self.preview_cache[theme.name] = self.workspace.load(theme.name)
            except (OSError, ValueError, ConfigError) as error:
                logger.warning("Cannot load color theme %s: %s", theme.name, error)
                self.preview_cache[theme.name] = None
                self.message = "Cannot load {}: {}".format(theme.name, error)
        return self.preview_cache[theme.name]

    def handle_key(self, key):
        if self.show_about:
            self.show_about = False
        elif key == ord("A"):
            logger.info("Showing About in the terminal theme builder.")
            self.show_about = True
            self.show_help = False
        elif key == ord("?"):
            self.show_help = not self.show_help
        elif key == ord("\t"):
            self.show_preview = not self.show_preview
        elif self.show_help:
            self.show_help = False
        elif self.draft is None:
            self.handle_picker_key(key)
        else:
            self.handle_editor_key(key)

    def handle_picker_key(self, key):
        if key in UP_KEYS and self.themes:
            self.picker_index = (self.picker_index - 1) % len(self.themes)
        elif key in DOWN_KEYS and self.themes:
            self.picker_index = (self.picker_index + 1) % len(self.themes)
        elif key in ENTER_KEYS or key == ord("e"):
            self.edit_selected()
        elif key == ord("n"):
            self.new_theme()
        elif key == ord("i") and self.selected_theme is not None:
            self.activate(self.selected_theme.name)
        elif key == ord("o"):
            self.activate(SYSTEM_COLOR_SCHEME)
        elif key == ord("r"):
            self.reload_themes()
            self.message = "Reloaded {} themes.".format(len(self.themes))
        elif key in (ord("q"), ESCAPE):
            self.running = False

    def edit_selected(self):
        colors = self.picker_colors()
        if colors is None:
            self.message = self.message or "No theme selected."
            return
        self.draft = ThemeDraft(self.selected_theme.name, colors)
        self.editor_offset = 0
        self.message = "Editing {}.".format(self.draft.name)

    def new_theme(self):
        base = self.picker_colors()
        if base is None:
            self.message = "Select a valid theme to base the new theme on."
            return
        name = self.prompt("New theme name (letters, digits, - or _): ")
        if name is None:
            self.message = "New theme cancelled."
            return
        try:
            validate_theme_name(name)
        except ValueError as error:
            self.message = str(error)
            return
        if name in self.workspace.names():
            self.message = "{} already exists; select it and press Enter to edit it.".format(name)
            return
        self.draft = ThemeDraft(name, base, saved=False)
        self.editor_offset = 0
        self.message = "New theme {} based on {}. Press s to save.".format(name, self.selected_theme.name)
        logger.info("Started new color theme %s based on %s.", name, self.selected_theme.name)

    # Theme editor ------------------------------------------------------

    def handle_editor_key(self, key):
        draft = self.draft
        if key in UP_KEYS:
            draft.move(-1)
        elif key in DOWN_KEYS:
            draft.move(1)
        elif key in ENTER_KEYS or key == ord("e"):
            self.edit_color()
        elif key in CHANNEL_KEYS:
            draft.adjust(*CHANNEL_KEYS[key])
        elif key == ord("u"):
            draft.revert_selected()
        elif key == ord("s"):
            self.save(draft.name)
        elif key == ord("a"):
            name = self.prompt("Save as: ", draft.name)
            if name is None:
                self.message = "Save cancelled."
            else:
                self.save(name)
        elif key == ord("i"):
            if self.save(draft.name):
                self.activate(draft.name)
        elif key in (ord("q"), ESCAPE):
            self.close_editor()

    def edit_color(self):
        key = self.draft.selected_key
        value = self.prompt("{} (#RRGGBB): ".format(key), self.draft.colors[key])
        if value is None:
            return
        try:
            self.draft.set_color(value)
        except ValueError as error:
            self.message = str(error)

    def save(self, name):
        draft = self.draft
        try:
            validate_theme_name(name)
        except ValueError as error:
            self.message = str(error)
            return False
        is_other_theme = name != draft.name or draft.saved_colors is None
        if is_other_theme and name in self.workspace.names() and not self.confirm(
                "{} already exists. Overwrite it? (y/n) ".format(name)):
            self.message = "Save cancelled."
            return False
        try:
            path = self.workspace.save(name, draft.colors)
        except OSError as error:
            self.message = "Could not save {}: {}".format(name, error)
            return False
        draft.mark_saved(name)
        self.preview_cache.pop(name, None)
        self.message = "Saved {} to {}.".format(name, path)
        return True

    def activate(self, name):
        try:
            self.workspace.activate(name)
        except (OSError, ValueError, ConfigError) as error:
            logger.warning("Could not activate color theme %s: %s", name, error)
            self.message = "Could not activate {}: {}".format(name, error)
            return
        self.active = name
        self.message = "{} is now the active theme. Restart SubSpace-client to apply it.".format(name)

    def close_editor(self):
        if self.draft.dirty and not self.confirm("Discard unsaved changes to {}? (y/n) ".format(self.draft.name)):
            return
        name = self.draft.name
        self.draft = None
        self.reload_themes(select=name)
        self.message = ""

    # Input -------------------------------------------------------------

    def prompt(self, label, initial=""):
        """Read a line in the status bar; returns None when cancelled with Esc."""
        text = initial
        self._set_cursor(1)
        try:
            while True:
                self.prompt_text = label + text
                self.render()
                key = self.screen.getch()
                if key in ENTER_KEYS:
                    return text.strip()
                if key == ESCAPE:
                    return None
                if key in BACKSPACE_KEYS:
                    text = text[:-1]
                elif 32 <= key < 127 and len(text) < MAX_INPUT:
                    text += chr(key)
        finally:
            self.prompt_text = None
            self._set_cursor(0)

    def confirm(self, question):
        self.prompt_text = question
        try:
            self.render()
            return self.screen.getch() in (ord("y"), ord("Y"))
        finally:
            self.prompt_text = None

    # Rendering ---------------------------------------------------------

    def render(self):
        self.screen.erase()
        self.palette.reset()
        height, width = self.screen.getmaxyx()
        if height < MIN_HEIGHT or width < MIN_WIDTH:
            self._put(0, 0, "Enlarge the terminal to at least {}x{}.".format(MIN_WIDTH, MIN_HEIGHT), width)
            self._put(1, 0, "Press q to quit.", width)
            self.screen.refresh()
            return
        header = " SubSpace Theme Builder  |  Themes: {}".format(self.workspace.theme_directory)
        self._put(0, 0, header.ljust(width), width, self.curses.A_REVERSE)
        side_by_side = width >= LIST_WIDTH + 2 + PREVIEW_WIDTH
        list_width = LIST_WIDTH if side_by_side else width
        if side_by_side or not self.show_preview:
            if self.draft is None:
                self._draw_picker(height, list_width)
            else:
                self._draw_editor(height, list_width)
        if side_by_side or self.show_preview:
            self._draw_preview_area(height, width, LIST_WIDTH + 2 if side_by_side else 0)
        if self.show_help:
            self._draw_help(width)
        if self.show_about:
            self._draw_about(height, width)
        status = self.prompt_text if self.prompt_text is not None else self.message
        self._put(height - 2, 0, status, width, self.curses.A_BOLD)
        self._put(height - 1, 0, PICKER_HINTS if self.draft is None else EDITOR_HINTS, width, self.curses.A_DIM)
        if self.prompt_text is not None:
            try:
                self.screen.move(height - 2, min(len(self.prompt_text), width - 1))
            except curses.error:
                pass
        self.screen.refresh()

    def _draw_picker(self, height, width):
        title = "Select a theme to edit"
        if self.active == SYSTEM_COLOR_SCHEME:
            title = "Select a theme (active: system)"
        self._put(1, 0, title, width, self.curses.A_BOLD)
        visible = height - 4
        self.picker_offset = scroll_offset(self.picker_offset, self.picker_index, visible)
        if not self.themes:
            self._put(2, 1, "No themes found.", width)
        for row, theme in enumerate(self.themes[self.picker_offset:self.picker_offset + visible]):
            index = self.picker_offset + row
            labels = (" active" if theme.name == self.active else "") + (" built-in" if theme.built_in else "")
            line = "{} {:<20}{}".format(">" if index == self.picker_index else " ", theme.name, labels)
            attribute = self.curses.A_REVERSE if index == self.picker_index else self.curses.A_NORMAL
            self._put(2 + row, 0, line, width, attribute)

    def _draw_editor(self, height, width):
        draft = self.draft
        title = "Editing {}{}".format(draft.name, " (unsaved)" if draft.dirty else "")
        self._put(1, 0, title, width, self.curses.A_BOLD)
        visible = height - 5
        self.editor_offset = scroll_offset(self.editor_offset, draft.selected, visible)
        for row, key in enumerate(COLOR_KEYS[self.editor_offset:self.editor_offset + visible]):
            index = self.editor_offset + row
            value = draft.colors[key]
            line = "{}{}{:<18} {}".format(">" if index == draft.selected else " ",
                                         "*" if draft.is_changed(key) else " ", key, value)
            attribute = self.curses.A_REVERSE if index == draft.selected else self.curses.A_NORMAL
            self._put(2 + row, 0, line, width, attribute)
            self._put(2 + row, 30, "      ", width, self.palette.attribute(contrast_text(value), value))
        self._put(height - 3, 0, COLOR_DESCRIPTIONS[draft.selected_key], width, self.curses.A_DIM)

    def _draw_preview_area(self, height, width, left):
        if self.draft is not None:
            colors, focus = self.draft.colors, self.draft.selected_key
        else:
            colors, focus = self.picker_colors(), None
        if colors is None:
            self._put(2, left, "No preview available.", width)
            return
        draw_preview(self.screen, 1, left, height - 3, width - left, colors, self.palette, focus)

    def _draw_help(self, width):
        help_width = min(width - 4, max(len(line) for line in HELP_LINES) + 2)
        for row, line in enumerate(HELP_LINES):
            self._put(2 + row, 2, " " + line.ljust(help_width - 1), width, self.curses.A_REVERSE)

    def _draw_about(self, height, width):
        text_width = width - 6
        rows = [row for line in ABOUT_LINES for row in (textwrap.wrap(line, text_width) or [""])]
        rows.append("Press any key to close.")
        visible = height - 2
        if len(rows) > visible:
            rows = rows[:visible - 1] + ["…"]
        for row, line in enumerate(rows):
            self._put(1 + row, 2, " " + line.ljust(text_width + 1), width, self.curses.A_REVERSE)

    def _put(self, row, column, text, width, attribute=0):
        if column >= width:
            return
        try:
            self.screen.addstr(row, column, text[:width - column], attribute)
        except curses.error:
            pass  # Writing the bottom-right cell raises after a successful write.

    def _set_cursor(self, visibility):
        try:
            self.curses.curs_set(visibility)
        except curses.error:
            pass


def run(workspace):
    os.environ.setdefault("ESCDELAY", "25")
    return curses.wrapper(lambda screen: ThemeBuilderApp(screen, curses, workspace).run())
