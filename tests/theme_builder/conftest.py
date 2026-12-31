# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import curses
import shutil

import pytest

from theme_builder.workspace import ThemeWorkspace
from utils.theme_files import BUNDLED_THEME_DIRECTORY


class FakeCurses:
    """Real curses constants with a fake color terminal, usable without initscr."""

    def __init__(self, has_colors=True, colors=256, pairs=256):
        self._has_colors = has_colors
        self.COLORS = colors
        self.COLOR_PAIRS = pairs
        self.pairs = {}
        self.cursor = []

    def __getattr__(self, name):
        return getattr(curses, name)

    def has_colors(self):
        return self._has_colors

    def start_color(self):
        pass

    def init_pair(self, pair, foreground, background):
        self.pairs[pair] = (foreground, background)

    def color_pair(self, pair):
        return pair << 8

    def curs_set(self, visibility):
        self.cursor.append(visibility)
        if visibility == 1 and not self._has_colors:
            raise curses.error("cursor unsupported")


class FakeScreen:
    """Character grid that raises like curses when writing past the screen."""

    def __init__(self, keys=(), size=(30, 110)):
        self.keys = list(keys)
        self.size = size
        self.attributes = {}
        self.erase()

    def erase(self):
        height, width = self.size
        self.grid = [[" "] * width for _ in range(height)]
        self.attributes = {}

    def getmaxyx(self):
        return self.size

    def getch(self):
        if not self.keys:
            raise AssertionError("The application asked for more keys than the test supplied.")
        key = self.keys.pop(0)
        return ord(key) if isinstance(key, str) else key

    def addstr(self, row, column, text, attribute=0):
        height, width = self.size
        if not (0 <= row < height and 0 <= column < width):
            raise curses.error("addstr outside the screen")
        for offset, character in enumerate(text):
            if column + offset >= width:
                raise curses.error("addstr wrapped")
            self.grid[row][column + offset] = character
            self.attributes[(row, column + offset)] = attribute
        if row == height - 1 and column + len(text) == width:
            raise curses.error("cursor moved past the bottom-right cell")

    def keypad(self, enabled):
        pass

    def refresh(self):
        pass

    def move(self, row, column):
        if row >= self.size[0]:
            raise curses.error("move outside the screen")

    def text(self):
        return "\n".join("".join(row) for row in self.grid)


def keys(*items):
    """Expand strings into key presses; integers pass through as special keys."""
    result = []
    for item in items:
        if isinstance(item, (str, list, tuple)):
            result.extend(item)
        else:
            result.append(item)
    return result


@pytest.fixture
def fake_curses():
    return FakeCurses()


@pytest.fixture
def config_path(tmp_path):
    path = tmp_path / "application.properties"
    path.write_text("[connection]\nhost = 127.0.0.1\n\n[appearance]\n# chosen theme\ncolor_scheme = brown\n")
    return path


@pytest.fixture
def workspace(tmp_path, config_path):
    installed = tmp_path / "color_scheme"
    installed.mkdir()
    shutil.copyfile(BUNDLED_THEME_DIRECTORY / "dark.properties", installed / "mine.properties")
    return ThemeWorkspace(installed, BUNDLED_THEME_DIRECTORY, config_path)
