# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from collections import deque
from dataclasses import dataclass, replace
import unicodedata

from PyQt6 import QtCore, QtGui, QtWidgets


COLORS = (
    "#000000", "#aa0000", "#00aa00", "#aa5500",
    "#0000aa", "#aa00aa", "#00aaaa", "#aaaaaa",
    "#555555", "#ff5555", "#55ff55", "#ffff55",
    "#5555ff", "#ff55ff", "#55ffff", "#ffffff",
)


@dataclass(frozen=True)
class Style:
    foreground: str = "#dddddd"
    background: str = "#101010"
    bold: bool = False
    underline: bool = False
    reverse: bool = False


@dataclass(frozen=True)
class Cell:
    text: str = " "
    style: Style = Style()


class AnsiTerminal(QtWidgets.QPlainTextEdit):
    """Bounded, incremental ANSI text terminal; no HTML or external resource loading."""

    def __init__(self, parent=None, columns=100, rows=30, history=1000):
        super().__init__(parent)
        self.columns, self.rows = columns, rows
        self.history = deque(maxlen=history)
        self.setReadOnly(True)
        self.setLineWrapMode(QtWidgets.QPlainTextEdit.LineWrapMode.NoWrap)
        self.setFont(QtGui.QFontDatabase.systemFont(QtGui.QFontDatabase.SystemFont.FixedFont))
        self.setStyleSheet("QPlainTextEdit { background: #101010; color: #dddddd; }")
        self.setMinimumSize(320, 220)
        self.reset_terminal()

    def blank_line(self):
        return [Cell(style=self.style) for _ in range(self.columns)]

    def reset_terminal(self):
        self.style = Style()
        self.screen = [self.blank_line() for _ in range(self.rows)]
        self.history.clear()
        self.row = self.column = 0
        self.saved_cursor = (0, 0)
        self.parser_state = "text"
        self.sequence = ""
        self.render()

    def newline(self):
        self.row += 1
        if self.row == self.rows:
            self.history.append(self.screen.pop(0))
            self.screen.append(self.blank_line())
            self.row -= 1

    def write_ansi(self, text):
        if not isinstance(text, str):
            raise ValueError("ANSI terminal output must be text.")
        if len(text) > 262144:
            raise ValueError("ANSI terminal output exceeds the 256 KiB response limit.")
        for char in text:
            if self.parser_state == "osc":
                if char == "\x07":
                    self.parser_state = "text"
                elif char == "\x1b":
                    self.parser_state = "osc-escape"
                continue
            if self.parser_state == "osc-escape":
                self.parser_state = "text" if char == "\\" else "osc"
                continue
            if self.parser_state == "escape":
                self.parser_state = "text"
                if char == "[":
                    self.sequence = ""
                    self.parser_state = "csi"
                elif char == "]":
                    self.parser_state = "osc"
                elif char == "7":
                    self.saved_cursor = (self.row, min(self.column, self.columns - 1))
                elif char == "8":
                    self.row, self.column = self.saved_cursor
                elif char == "c":
                    self.reset_terminal()
                continue
            if self.parser_state == "csi":
                if "@" <= char <= "~":
                    self.execute_csi(char, self.sequence)
                    self.parser_state = "text"
                elif char == "\x1b":
                    self.parser_state = "escape"
                elif len(self.sequence) < 128:
                    self.sequence += char
                else:
                    self.parser_state = "discard-csi"
                continue
            if self.parser_state == "discard-csi":
                if "@" <= char <= "~":
                    self.parser_state = "text"
                continue
            if char == "\x1b":
                self.parser_state = "escape"
            elif char == "\r":
                self.column = 0
            elif char == "\n":
                self.newline()
            elif char == "\b":
                self.column = max(0, min(self.column, self.columns) - 1)
            elif char == "\t":
                self.column = min(self.columns, (self.column // 8 + 1) * 8)
            elif ord(char) >= 32 and char != "\x7f":
                if unicodedata.combining(char):
                    index = min(self.column, self.columns) - 1
                    if index >= 0:
                        cell = self.screen[self.row][index]
                        self.screen[self.row][index] = Cell(cell.text + char, cell.style)
                    continue
                width = 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1
                if self.column + width > self.columns:
                    self.column = 0
                    self.newline()
                self.screen[self.row][self.column] = Cell(char, self.style)
                if width == 2:
                    self.screen[self.row][self.column + 1] = Cell("", self.style)
                self.column += width
        self.render()

    def execute_csi(self, final, sequence):
        if sequence.startswith(("?", ">", "!")) or any(char not in "0123456789;" for char in sequence):
            return
        parameters = [int(part or 0) for part in sequence.split(";")]
        amount = max(1, parameters[0])
        if final == "m":
            self.sgr(parameters)
        elif final in ("H", "f"):
            self.row = min(self.rows - 1, max(0, parameters[0] - 1))
            self.column = min(self.columns - 1, max(0, (parameters[1] if len(parameters) > 1 else 1) - 1))
        elif final in ("A", "B"):
            self.row = min(self.rows - 1, max(0, self.row + (-amount if final == "A" else amount)))
        elif final in ("C", "D"):
            self.column = min(self.columns - 1, max(0, self.column + (-amount if final == "D" else amount)))
        elif final in ("E", "F"):
            self.row = min(self.rows - 1, max(0, self.row + (-amount if final == "F" else amount)))
            self.column = 0
        elif final == "G":
            self.column = min(self.columns - 1, amount - 1)
        elif final == "s":
            self.saved_cursor = (self.row, min(self.column, self.columns - 1))
        elif final == "u":
            self.row, self.column = self.saved_cursor
        elif final == "K":
            self.erase_line(parameters[0])
        elif final == "J":
            mode = parameters[0]
            if mode in (2, 3):
                self.screen = [self.blank_line() for _ in range(self.rows)]
                if mode == 3:
                    self.history.clear()
            elif mode == 0:
                self.erase_line(0)
                for row in range(self.row + 1, self.rows):
                    self.screen[row] = self.blank_line()
            elif mode == 1:
                self.erase_line(1)
                for row in range(self.row):
                    self.screen[row] = self.blank_line()

    def erase_line(self, mode):
        column = min(self.column, self.columns - 1)
        start, end = {0: (column, self.columns), 1: (0, column + 1),
                      2: (0, self.columns)}.get(mode, (0, 0))
        self.screen[self.row][start:end] = [Cell(style=self.style) for _ in range(end - start)]

    @staticmethod
    def indexed_color(index):
        if index < 16:
            return COLORS[index]
        if index < 232:
            value = index - 16
            levels = (0, 95, 135, 175, 215, 255)
            return "#{:02x}{:02x}{:02x}".format(levels[value // 36], levels[value // 6 % 6], levels[value % 6])
        gray = 8 + (index - 232) * 10
        return "#{0:02x}{0:02x}{0:02x}".format(gray)

    def sgr(self, parameters):
        index = 0
        while index < len(parameters):
            code = parameters[index]
            if code == 0:
                self.style = Style()
            elif code in (1, 22):
                self.style = replace(self.style, bold=code == 1)
            elif code in (4, 24):
                self.style = replace(self.style, underline=code == 4)
            elif code in (7, 27):
                self.style = replace(self.style, reverse=code == 7)
            elif 30 <= code <= 37 or 90 <= code <= 97:
                self.style = replace(self.style, foreground=COLORS[code - 30 if code < 90 else code - 90 + 8])
            elif 40 <= code <= 47 or 100 <= code <= 107:
                self.style = replace(self.style, background=COLORS[code - 40 if code < 100 else code - 100 + 8])
            elif code in (39, 49):
                field = "foreground" if code == 39 else "background"
                self.style = replace(self.style, **{field: getattr(Style(), field)})
            elif code in (38, 48) and index + 2 < len(parameters):
                field = "foreground" if code == 38 else "background"
                mode = parameters[index + 1]
                if mode == 5 and 0 <= parameters[index + 2] <= 255:
                    self.style = replace(self.style, **{field: self.indexed_color(parameters[index + 2])})
                    index += 2
                elif mode == 2 and index + 4 < len(parameters):
                    rgb = parameters[index + 2:index + 5]
                    if all(0 <= value <= 255 for value in rgb):
                        self.style = replace(self.style, **{field: "#{:02x}{:02x}{:02x}".format(*rgb)})
                    index += 4
            index += 1

    def render(self):
        scroll = self.verticalScrollBar()
        at_bottom, position = scroll.value() >= scroll.maximum() - 2, scroll.value()
        self.setUpdatesEnabled(False)
        try:
            self.clear()
            cursor = QtGui.QTextCursor(self.document())
            lines = list(self.history) + self.screen
            last = len(lines) - 1
            while last > 0 and all(cell.text in ("", " ") for cell in lines[last]):
                last -= 1
            for row, cells in enumerate(lines[:last + 1]):
                end = len(cells)
                while end and cells[end - 1].text == " " and cells[end - 1].style == Style():
                    end -= 1
                index = 0
                while index < end:
                    style = cells[index].style
                    segment = []
                    while index < end and cells[index].style == style:
                        segment.append(cells[index].text)
                        index += 1
                    formatting = QtGui.QTextCharFormat()
                    foreground, background = style.foreground, style.background
                    if style.reverse:
                        foreground, background = background, foreground
                    formatting.setForeground(QtGui.QColor(foreground))
                    formatting.setBackground(QtGui.QColor(background))
                    formatting.setFontWeight(QtGui.QFont.Weight.Bold if style.bold else QtGui.QFont.Weight.Normal)
                    formatting.setFontUnderline(style.underline)
                    cursor.insertText("".join(segment), formatting)
                if row < last:
                    cursor.insertBlock()
            scroll.setValue(scroll.maximum() if at_bottom else position)
        finally:
            self.setUpdatesEnabled(True)
