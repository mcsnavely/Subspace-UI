# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtCore, QtWidgets


class EchoWidget(QtWidgets.QWidget):
    API_VERSION = 1
    CAPABILITIES = frozenset({"text-display"})

    def __init__(self, context, parent=None):
        super().__init__(parent)
        self.context = context
        layout = QtWidgets.QVBoxLayout(self)
        self.input = QtWidgets.QLineEdit(self)
        self.input.setPlaceholderText("Message to the server plugin")
        layout.addWidget(self.input)
        self.send = QtWidgets.QPushButton("Send Echo", self)
        self.send.clicked.connect(self.send_echo)
        layout.addWidget(self.send)
        self.output = QtWidgets.QLabel(self)
        self.output.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.output.setWordWrap(True)
        layout.addWidget(self.output)
        context.response.connect(self.received)
        context.error.connect(self.failed)

    def send_echo(self):
        self.send.setEnabled(False)
        self.context.request("ECHO", {"text": self.input.text()})

    @QtCore.pyqtSlot(str, object)
    def received(self, action, result):
        self.send.setEnabled(True)
        self.output.setText(result["text"])

    @QtCore.pyqtSlot(str, str)
    def failed(self, action, message):
        self.send.setEnabled(True)
        self.output.setText(message)
