# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import curses

from theme_builder.preview import PREVIEW_HEIGHT, PREVIEW_WIDTH, draw_preview
from theme_builder.terminal_colors import TerminalPalette
from tests.theme_builder.conftest import FakeCurses, FakeScreen
from utils.theme_files import BUNDLED_THEME_DIRECTORY, COLOR_KEYS, load_theme


def test_preview_shows_every_theme_color_on_mock_components():
    screen = FakeScreen(size=(PREVIEW_HEIGHT, PREVIEW_WIDTH))
    colors = load_theme("aurora", (BUNDLED_THEME_DIRECTORY,))
    used = draw_preview(screen, 0, 0, PREVIEW_HEIGHT, PREVIEW_WIDTH, colors, TerminalPalette(FakeCurses()))
    assert used == set(COLOR_KEYS)
    text = screen.text()
    for label in ("Welcome", "Alerts*", "Search:", "report.txt", "subspace.local/help", "Tooltip",
                  "Server offline", "GET  /system/status", "POST /chat/message", "3D panel"):
        assert label in text


def test_focused_color_is_underlined_and_drawing_is_clipped():
    screen = FakeScreen(size=(5, 30))
    colors = load_theme("dark", (BUNDLED_THEME_DIRECTORY,))
    draw_preview(screen, 0, 0, 5, 30, colors, TerminalPalette(FakeCurses()), focus_key="highlight")
    welcome = screen.text().splitlines()[1].index("Welcome")
    assert screen.attributes[(1, welcome)] & curses.A_UNDERLINE
    title = screen.text().splitlines()[0].index("SubSpace")
    assert not screen.attributes[(0, title)] & curses.A_UNDERLINE
    assert len(screen.text().splitlines()) == 5
