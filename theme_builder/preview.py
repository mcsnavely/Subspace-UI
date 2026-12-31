# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

"""Draws a mock SubSpace screen that exercises every theme color."""
import curses


PREVIEW_WIDTH = 60
PREVIEW_HEIGHT = 22


class Canvas:
    """Clipped drawing region whose colors are referenced by theme key."""

    def __init__(self, window, top, left, height, width, colors, palette, focus_key=None):
        self.window = window
        self.top = top
        self.left = left
        self.height = height
        self.width = width
        self.colors = colors
        self.palette = palette
        self.focus_key = focus_key
        self.used_keys = set()

    def text(self, row, column, text, foreground, background, bold=False):
        self.used_keys.update((foreground, background))
        if not 0 <= row < self.height or column >= self.width:
            return
        text = text[:self.width - column]
        attribute = self.palette.attribute(self.colors[foreground], self.colors[background])
        if bold:
            attribute |= curses.A_BOLD
        if self.focus_key in (foreground, background):
            attribute |= curses.A_UNDERLINE
        try:
            self.window.addstr(self.top + row, self.left + column, text, attribute)
        except curses.error:
            pass  # Writing the bottom-right cell raises after a successful write.

    def fill(self, row, column, width, background):
        self.text(row, column, " " * width, background, background)


def draw_preview(window, top, left, height, width, colors, palette, focus_key=None):
    """Render the mock screen; components using focus_key are underlined.

    Returns the set of theme keys drawn so callers and tests can verify coverage.
    """
    canvas = Canvas(window, top, left, height, min(width, PREVIEW_WIDTH), colors, palette, focus_key)
    w = canvas.width
    for row in range(PREVIEW_HEIGHT):
        canvas.fill(row, 0, w, "window")
    canvas.text(0, 1, "SubSpace - Dashboard", "window_text", "window", bold=True)
    canvas.text(0, w - 14, "[ Connected ]", "outgoing", "window")

    canvas.text(1, 1, " Welcome ", "highlighted_text", "highlight", bold=True)
    canvas.text(1, 11, " Messages ", "button_text", "button")
    canvas.text(1, 22, " Alerts* ", "attention", "button")
    canvas.text(1, 32, " Chat* ", "attention_selected", "highlight")
    canvas.text(1, 40, " Admin ", "disabled_text", "button")
    canvas.text(2, 0, "-" * w, "mid", "window")

    canvas.text(3, 1, " Chat ", "highlighted_text", "highlight")
    canvas.text(3, 7, " Files ", "button_text", "button")
    canvas.text(3, 14, " Users ", "button_text", "button")
    canvas.text(4, 1, "Search:", "window_text", "window")
    canvas.text(4, 9, " status report_".ljust(24), "text", "base")
    canvas.text(4, 35, "Disabled:", "disabled_text", "window")
    canvas.text(4, 45, " n/a ".ljust(10), "disabled_text", "base")

    rows = (("Name", "Size", "Owner"), ("report.txt", "4 KB", "admin"),
            ("notes.md", "12 KB", "pilot"), ("map.png", "1 MB", "pilot"), ("log.zip", "8 MB", "admin"))
    canvas.text(5, 1, " ".join(cell.ljust(14) for cell in rows[0]).ljust(46), "button_text", "button", bold=True)
    for index, cells in enumerate(rows[1:]):
        line = " ".join(cell.ljust(14) for cell in cells).ljust(46)
        if index == 1:
            canvas.text(6 + index, 1, line, "highlighted_text", "highlight")
        else:
            canvas.text(6 + index, 1, line, "text", "alternate_base" if index % 2 else "base")

    canvas.text(11, 1, "Docs: ", "window_text", "window")
    canvas.text(11, 7, "subspace.local/help", "link", "window")
    canvas.text(11, 28, "visited: subspace.local/faq", "link_visited", "window")
    canvas.text(12, 1, "! Server offline - retrying", "bright_text", "window", bold=True)
    canvas.text(13, 4, "+" + "-" * 30 + "+", "mid", "window")
    canvas.text(14, 4, "|", "mid", "window")
    canvas.text(14, 5, " Tooltip: click to open chat  ", "tooltip_text", "tooltip_base")
    canvas.text(14, 35, "|", "mid", "window")
    canvas.text(15, 4, "+" + "-" * 30 + "+", "mid", "window")

    canvas.text(16, 1, "Network log", "window_text", "window", bold=True)
    canvas.text(17, 1, " <- GET  /system/status".ljust(30), "attention", "base")
    canvas.text(18, 1, " -> POST /chat/message".ljust(30), "outgoing", "base")

    canvas.fill(16, 36, 20, "light")
    canvas.text(17, 36, " ", "midlight", "midlight")
    canvas.text(17, 37, "  3D panel  ".center(18), "button_text", "button")
    canvas.text(17, 55, " ", "dark", "dark")
    canvas.text(18, 36, " ", "midlight", "midlight")
    canvas.fill(18, 37, 18, "button")
    canvas.text(18, 55, " ", "dark", "dark")
    canvas.fill(19, 36, 20, "dark")
    canvas.fill(20, 37, 20, "shadow")
    canvas.text(19, 1, "light/midlight/dark/shadow bevel ->", "window_text", "window")
    return canvas.used_keys
