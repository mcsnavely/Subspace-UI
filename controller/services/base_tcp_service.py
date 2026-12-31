# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import socket

from PyQt6.QtCore import QObject, pyqtSignal


class BaseTcpService(QObject):

    connection_progress = pyqtSignal(int)

    def __init__(self, protocol):
        super().__init__()
        self._ready = False
        self._socket = None
        self._protocol = protocol
        self._socket_monitor = None

    def connect(self, address, port):
        self.connection_progress.emit(10)
        self._socket = socket.create_connection((address, port), timeout=5)
        self.connection_progress.emit(35)
        print("Socket successfully connected")
        self._ready = True
        self._handshake()
        self.connection_progress.emit(70)

    def _handshake(self):
        done = False
        while not done:
            done = self._protocol.connect_as_client(self._socket)

    def is_ready(self) -> bool:
        return self._ready

    def close(self) -> None:
        self._ready = False
        if self._socket_monitor is not None:
            self._socket_monitor.stop_listening()
        if self._socket is not None:
            self._socket.close()

    def set_protocol(self, protocol):
        self._protocol = protocol
