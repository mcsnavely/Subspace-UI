# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import ipaddress
import logging
import unicodedata
from urllib.parse import urlsplit

from PyQt6 import QtCore, QtGui, QtWidgets

from .ansi_terminal import AnsiTerminal


RESET = "\x1b[0m"
BRICK = "\x1b[1;91;40m"
COLORS = ("\x1b[1;96m", "\x1b[1;93m", "\x1b[1;95m", "\x1b[1;92m")
FIELDS = ("site", "name", "ip", "port", "description")
logger = logging.getLogger(__name__)


def valid_entry(entry):
    return (isinstance(entry, dict)
            and all(isinstance(entry.get(field), str) for field in FIELDS if field != "port")
            and type(entry.get("port")) is int and 1 <= entry["port"] <= 65535)


def display_width(text):
    return sum(0 if unicodedata.combining(char) else
               2 if unicodedata.east_asian_width(char) in ("W", "F") else 1 for char in text)


def wrap_text(text, columns):
    text = "".join(char if char.isprintable() else " " for char in str(text))
    lines, line = [], ""
    for char in text:
        if line and display_width(line + char) > columns:
            lines.append(line.rstrip())
            line = ""
        line += char
    lines.append(line.strip())
    return lines


def wall_lines(entries, columns, query=""):
    columns = max(24, columns)
    width = min(100, columns)
    inner = width - 8
    margin = " " * ((columns - width) // 2)
    lines = []

    def bricks(offset):
        pattern = ("__|____" if offset else "|____|_")
        lines.append(margin + BRICK + (pattern * (width // len(pattern) + 1))[:width] + RESET)

    def centered(text, color):
        for line in wrap_text(text, inner):
            padding = inner - display_width(line)
            content = " " * (padding // 2) + line + " " * (padding - padding // 2)
            lines.append(margin + BRICK + "|##|" + color + content + BRICK + "|##|" + RESET)

    bricks(False)
    bricks(True)
    centered("SYSTEM GRAFFITI", COLORS[0])
    centered("Search: " + query if query else "ALL SITES", COLORS[1])
    centered(str(len(entries)) + " site(s)", COLORS[2])
    centered("", RESET)
    if not entries:
        centered("No matching sites." if query else "The wall is empty. Add your site!", COLORS[1])
    for index, entry in enumerate(entries):
        color = COLORS[index % len(COLORS)]
        centered(entry["name"], color)
        centered(entry["site"], color)
        ip = entry["ip"]
        centered(("[" + ip + "]" if ":" in ip else ip) + ":" + str(entry["port"]), color)
        centered(entry["description"], color)
        centered("", RESET)
    bricks(True)
    bricks(False)
    return lines


class GraffitiWidget(QtWidgets.QWidget):
    API_VERSION = 1
    CAPABILITIES = frozenset({"ansi-terminal"})

    def __init__(self, context, parent=None):
        super().__init__(parent)
        self.context = context
        self.entries = []
        self.query = ""
        self.busy = False
        self.loaded = False
        self.pending = None
        self.editor = None
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        actions = QtWidgets.QHBoxLayout()
        self.add_button = QtWidgets.QPushButton("Add Site", self)
        self.list_button = QtWidgets.QPushButton("List All", self)
        self.search_input = QtWidgets.QLineEdit(self)
        self.search_input.setPlaceholderText("Search name, site, IP, port, or description")
        self.search_input.setMaxLength(200)
        self.search_input.setMinimumWidth(32)
        self.search_button = QtWidgets.QPushButton("Search", self)
        for widget in (self.add_button, self.list_button, self.search_input, self.search_button):
            actions.addWidget(widget)
        layout.addLayout(actions)
        self.terminal = AnsiTerminal(self, columns=80, rows=20, history=0)
        font = QtGui.QFontDatabase.systemFont(QtGui.QFontDatabase.SystemFont.FixedFont)
        font.setFamily("monospace")
        font.setStyleHint(QtGui.QFont.StyleHint.Monospace)
        font.setFixedPitch(True)
        self.terminal.setFont(font)
        self.terminal.setMinimumSize(160, 60)
        layout.addWidget(self.terminal, 1)
        self.status = QtWidgets.QLabel(self)
        self.status.setWordWrap(True)
        self.status.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        layout.addWidget(self.status)
        self.add_button.clicked.connect(self.open_editor)
        self.list_button.clicked.connect(self.list_all)
        self.search_button.clicked.connect(self.search)
        self.search_input.returnPressed.connect(self.search)
        context.response.connect(self.received)
        context.error.connect(self.failed)
        self.redraw_timer = QtCore.QTimer(self)
        self.redraw_timer.setSingleShot(True)
        self.redraw_timer.timeout.connect(self.redraw)
        self.terminal.viewport().installEventFilter(self)
        self.redraw()

    def eventFilter(self, watched, event):
        if event.type() == QtCore.QEvent.Type.Resize:
            self.redraw_timer.start(0)
        return False

    def showEvent(self, event):
        super().showEvent(event)
        if not self.loaded and not self.busy:
            self.list_all()

    def redraw(self):
        columns = max(24, int(self.terminal.viewport().width()
                              / self.terminal.fontMetrics().horizontalAdvance("M")) - 2)
        lines = wall_lines(self.entries, columns, self.query)
        self.terminal.columns = columns
        self.terminal.rows = len(lines)
        scroll = self.terminal.verticalScrollBar()
        position = scroll.value()
        self.terminal.reset_terminal()
        output = "\r\n".join(lines)
        for offset in range(0, len(output), 262144):
            self.terminal.write_ansi(output[offset:offset + 262144])
        scroll.setValue(position)

    def request(self, action, payload):
        if self.busy:
            return
        logger.info("Requesting System Graffiti action %s.", action)
        self.busy = True
        self.pending = action
        self.pending_query = payload.get("query", "")
        for button in (self.add_button, self.list_button, self.search_button):
            button.setEnabled(False)
        if self.editor is not None:
            self.editor.save_button.setEnabled(False)
        self.status.setText("Working...")
        self.context.request(action, payload)

    def finish(self):
        self.busy = False
        self.pending = None
        for button in (self.add_button, self.list_button, self.search_button):
            button.setEnabled(True)
        if self.editor is not None:
            self.editor.save_button.setEnabled(True)

    def list_all(self):
        if self.busy:
            return
        self.search_input.clear()
        self.request("LIST_ALL", {})

    def search(self):
        if not self.busy:
            self.request("SEARCH", {"query": self.search_input.text().strip()})

    @QtCore.pyqtSlot(str, object)
    def received(self, action, result):
        if action != self.pending:
            return
        if not isinstance(result, dict) or (action != "ADD" and (
                not isinstance(result.get("entries"), list)
                or any(not valid_entry(entry) for entry in result["entries"]))):
            self.failed(action, "The server returned an invalid graffiti response.")
            return
        if action == "ADD":
            if not valid_entry(result.get("entry")):
                self.failed(action, "The server did not confirm the saved site.")
                return
            if self.editor is not None:
                self.editor.accept()
                for field in self.editor.fields.values():
                    field.clear()
                self.editor.port.setValue(1776)
                self.editor.error.clear()
            logger.info("System Graffiti site saved successfully.")
            self.finish()
            self.list_all()
            return
        self.entries = result["entries"]
        self.query = self.pending_query
        self.loaded = True
        self.finish()
        self.status.setText(str(len(self.entries)) + " site(s). All entries are shared with other users.")
        logger.info("Completed System Graffiti action %s with %s sites.", action, len(self.entries))
        self.redraw()

    @QtCore.pyqtSlot(str, str)
    def failed(self, action, message):
        if action != self.pending:
            return
        self.finish()
        logger.error("System Graffiti action %s failed: %s", action, message)
        self.status.setText(message)
        if action == "ADD" and self.editor is not None:
            self.editor.error.setText(message)

    def open_editor(self):
        if self.editor is None:
            self.editor = SiteEditor(self)
        self.editor.show()
        self.editor.raise_()
        self.editor.activateWindow()


class SiteEditor(QtWidgets.QDialog):
    def __init__(self, wall):
        super().__init__(wall)
        self.wall = wall
        self.setWindowTitle("Add your site to System Graffiti")
        self.setModal(True)
        layout = QtWidgets.QVBoxLayout(self)
        form = QtWidgets.QFormLayout()
        self.fields = {}
        for key, label, limit, placeholder in (
                ("site", "Site URL", 500, "https://example.com or subspace://192.0.2.1:1776"),
                ("name", "Name", 100, "Your system or site name"),
                ("ip", "IP address", 45, "192.0.2.1 or 2001:db8::1"),
                ("description", "Description", 1000, "Tell people about your site")):
            field = QtWidgets.QLineEdit(self)
            field.setMaxLength(limit)
            field.setPlaceholderText(placeholder)
            self.fields[key] = field
            form.addRow(label, field)
        self.port = QtWidgets.QSpinBox(self)
        self.port.setRange(1, 65535)
        self.port.setValue(1776)
        form.insertRow(3, "Port", self.port)
        layout.addLayout(form)
        self.error = QtWidgets.QLabel(self)
        self.error.setWordWrap(True)
        self.error.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        layout.addWidget(self.error)
        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Save | QtWidgets.QDialogButtonBox.StandardButton.Cancel, self)
        self.save_button = buttons.button(QtWidgets.QDialogButtonBox.StandardButton.Save)
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.resize(500, 260)

    def save(self):
        values = {key: field.text().strip() for key, field in self.fields.items()}
        for key, value in values.items():
            if not value or not all(char.isprintable() for char in value):
                self.error.setText(key.capitalize() + " is required and must be printable text.")
                self.fields[key].setFocus()
                return
        try:
            site = urlsplit(values["site"])
            if site.port is not None and not 1 <= site.port <= 65535:
                raise ValueError("Site port is invalid.")
        except ValueError:
            self.error.setText("Site must be a valid URL with a port between 1 and 65535.")
            self.fields["site"].setFocus()
            return
        if site.scheme.lower() not in ("http", "https", "telnet", "subspace") or not site.hostname or site.username is not None:
            self.error.setText("Site must be an http, https, telnet, or subspace URL without credentials.")
            self.fields["site"].setFocus()
            return
        try:
            ipaddress.ip_address(values["ip"])
        except ValueError:
            self.error.setText("IP must be a numeric IPv4 or IPv6 address.")
            self.fields["ip"].setFocus()
            return
        self.error.clear()
        values["port"] = self.port.value()
        self.wall.request("ADD", values)
