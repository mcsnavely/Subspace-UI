# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import pytest

from theme_builder.terminal_colors import (TerminalPalette, adjust_channel, contrast_text, hex_to_rgb,
                                           nearest_terminal_color, rgb_to_hex)
from tests.theme_builder.conftest import FakeCurses


def test_hex_conversion_and_channel_adjustment_clamp():
    assert hex_to_rgb("#0a80ff") == (10, 128, 255)
    assert rgb_to_hex(10, 128, 255) == "#0a80ff"
    assert adjust_channel("#0a80ff", "red", -16) == "#0080ff"
    assert adjust_channel("#0a80ff", "blue", 8) == "#0a80ff"
    assert adjust_channel("#0a80ff", "green", 8) == "#0a88ff"


def test_contrast_text_is_readable():
    assert contrast_text("#ffffff") == "#000000"
    assert contrast_text("#101020") == "#ffffff"


@pytest.mark.parametrize("value, available, expected", [
    ("#000000", 256, 16), ("#ffffff", 256, 231), ("#ff0000", 256, 196),
    ("#808080", 256, 244), ("#5f87af", 256, 67),
    ("#ff0000", 8, 1), ("#f0f0f0", 8, 7), ("#ff0000", 16, 9),
])
def test_nearest_terminal_color(value, available, expected):
    assert nearest_terminal_color(value, available) == expected


def test_palette_reuses_pairs_and_resets():
    fake = FakeCurses()
    palette = TerminalPalette(fake)
    first = palette.attribute("#000000", "#ffffff")
    assert palette.attribute("#010101", "#fefefe") == first == 1 << 8
    assert palette.attribute("#ffffff", "#000000") == 2 << 8
    assert fake.pairs == {1: (16, 231), 2: (231, 16)}
    palette.reset()
    assert palette.attribute("#ffffff", "#000000") == 1 << 8


def test_palette_falls_back_when_pairs_are_exhausted_or_colors_missing():
    import curses

    palette = TerminalPalette(FakeCurses(pairs=2))
    assert palette.attribute("#000000", "#ffffff") == 1 << 8
    assert palette.attribute("#ffffff", "#000000") == curses.A_NORMAL
    monochrome = TerminalPalette(FakeCurses(has_colors=False))
    assert not monochrome.enabled
    assert monochrome.attribute("#000000", "#ffffff") == curses.A_NORMAL
