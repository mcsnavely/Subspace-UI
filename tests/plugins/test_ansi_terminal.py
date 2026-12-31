# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import importlib.util
from pathlib import Path

from PyQt6 import QtGui
import pytest


MODULE = Path(__file__).resolve().parents[2] / "examples" / "system-graffiti" / "client" / "ansi_terminal.py"
SPEC = importlib.util.spec_from_file_location("system_graffiti_ansi_terminal", MODULE)
ANSI = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ANSI)


@pytest.fixture
def terminal(qtbot):
    widget = ANSI.AnsiTerminal()
    qtbot.addWidget(widget)
    return widget


def test_ansi_sgr_handles_split_sequences_256_and_rgb_colors(terminal):
    terminal.write_ansi("\x1b[")
    terminal.write_ansi("1;4;31mred\x1b[0m ")
    terminal.write_ansi("\x1b[38;5;196mindexed\x1b[0m ")
    terminal.write_ansi("\x1b[38;2;1;2;3mRGB\x1b[48;5;22mX")
    assert terminal.toPlainText().startswith("red indexed RGBX")
    assert terminal.screen[0][0].style.bold
    assert terminal.screen[0][0].style.underline
    assert terminal.screen[0][0].style.foreground == "#aa0000"
    assert terminal.screen[0][4].style.foreground == "#ff0000"
    assert terminal.screen[0][12].style.foreground == "#010203"
    assert terminal.screen[0][15].style.background == "#005f00"
    cursor = QtGui.QTextCursor(terminal.document())
    cursor.setPosition(1)
    assert cursor.charFormat().foreground().color().name() == "#aa0000"


def test_ansi_cursor_erase_overwrite_and_save_restore(terminal):
    terminal.write_ansi("abcdef\rXY\x1b[K")
    assert terminal.toPlainText() == "XY"
    terminal.write_ansi("\x1b[2;3HQ\x1b[s\x1b[1;1HZ\x1b[uR")
    assert terminal.toPlainText().splitlines()[:2] == ["ZY", "  QR"]
    terminal.write_ansi("\x1b[2J\x1b[Hreset")
    assert terminal.toPlainText() == "reset"
    terminal.write_ansi("\x1b[2K")
    assert terminal.toPlainText().strip() == ""


def test_ansi_scrollback_wrap_unicode_and_untrusted_controls(terminal):
    small = ANSI.AnsiTerminal(columns=5, rows=2, history=3)
    try:
        small.write_ansi("12345X\r\nnext\r\nlast")
        assert small.toPlainText().splitlines() == ["12345", "X", "next", "last"]
        for index in range(10):
            small.write_ansi("\r\nline")
        assert len(small.history) == 3
        assert len(small.toPlainText().splitlines()) <= 5
        small.reset_terminal()
        small.write_ansi("e\u0301\u754c\x1b]8;;https://example.invalid\x07link\x1b]8;;\x1b\\")
        assert "\x1b" not in small.toPlainText()
        assert "http" not in small.toPlainText()
        assert small.screen[0][0].text == "e\u0301"
        assert small.screen[0][1].text == "\u754c"
        terminal.write_ansi('<img src="file:///private"/>')
        assert terminal.toPlainText() == '<img src="file:///private"/>'
    finally:
        small.deleteLater()


def test_ansi_response_and_parser_are_bounded(terminal):
    with pytest.raises(ValueError, match="limit"):
        terminal.write_ansi("x" * 262145)
    terminal.write_ansi("\x1b[" + ";" * 1024 + "mvalid")
    assert terminal.toPlainText() == "valid"
