# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

"""Approximate #rrggbb theme colors with the colors a curses terminal offers."""
import logging


logger = logging.getLogger(__name__)
_CUBE_LEVELS = (0, 95, 135, 175, 215, 255)
# xterm defaults for the 16 ANSI colors, in curses color-number order.
_ANSI_COLORS = (
    (0, 0, 0), (205, 0, 0), (0, 205, 0), (205, 205, 0),
    (0, 0, 238), (205, 0, 205), (0, 205, 205), (229, 229, 229),
    (127, 127, 127), (255, 0, 0), (0, 255, 0), (255, 255, 0),
    (92, 92, 255), (255, 0, 255), (0, 255, 255), (255, 255, 255),
)
CHANNELS = ("red", "green", "blue")


def hex_to_rgb(value):
    return tuple(int(value[index:index + 2], 16) for index in (1, 3, 5))


def rgb_to_hex(red, green, blue):
    return "#{:02x}{:02x}{:02x}".format(red, green, blue)


def adjust_channel(value, channel, delta):
    """Shift one RGB channel, clamped to 0-255."""
    rgb = list(hex_to_rgb(value))
    index = CHANNELS.index(channel)
    rgb[index] = max(0, min(255, rgb[index] + delta))
    return rgb_to_hex(*rgb)


def contrast_text(value):
    """Readable label color on a swatch of the given background."""
    red, green, blue = hex_to_rgb(value)
    return "#000000" if 0.2126 * red + 0.7152 * green + 0.0722 * blue > 140 else "#ffffff"


def _distance(first, second):
    return sum((a - b) ** 2 for a, b in zip(first, second))


def _palette_256():
    colors = {}
    for index in range(216):
        colors[16 + index] = (_CUBE_LEVELS[index // 36], _CUBE_LEVELS[index // 6 % 6], _CUBE_LEVELS[index % 6])
    for index in range(24):
        level = 8 + index * 10
        colors[232 + index] = (level, level, level)
    return colors


# Only the cube/grayscale ramp: terminals commonly recolor ANSI colors 0-15.
_PALETTE_256 = _palette_256()


def nearest_terminal_color(value, available):
    """Closest curses color number for #rrggbb given the terminal's color count."""
    rgb = hex_to_rgb(value)
    if available >= 256:
        candidates = _PALETTE_256
    else:
        candidates = dict(enumerate(_ANSI_COLORS[:min(available, 16)]))
    return min(candidates, key=lambda index: (_distance(candidates[index], rgb), index))


class TerminalPalette:
    """Allocates curses color pairs for (foreground, background) hex colors.

    The curses module is injected so tests can substitute a fake terminal.
    """

    def __init__(self, curses_module):
        self._curses = curses_module
        self._pairs = {}
        self.colors = 0
        self.pair_limit = 0
        self.enabled = False
        if not curses_module.has_colors():
            logger.info("Terminal has no color support; the preview is monochrome.")
            return
        curses_module.start_color()
        self.colors = curses_module.COLORS
        self.pair_limit = curses_module.COLOR_PAIRS
        self.enabled = self.colors >= 8 and self.pair_limit > 1
        logger.info("Terminal offers %s colors and %s color pairs.", self.colors, self.pair_limit)

    def attribute(self, foreground, background):
        """Curses attribute for text drawn in foreground on background."""
        if not self.enabled:
            return self._curses.A_NORMAL
        key = (nearest_terminal_color(foreground, self.colors),
               nearest_terminal_color(background, self.colors))
        pair = self._pairs.get(key)
        if pair is None:
            pair = len(self._pairs) + 1
            if pair >= self.pair_limit:
                return self._curses.A_NORMAL
            self._curses.init_pair(pair, *key)
            self._pairs[key] = pair
        return self._curses.color_pair(pair)

    def reset(self):
        """Release pair allocations before redrawing the whole screen."""
        self._pairs.clear()
