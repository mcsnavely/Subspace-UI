# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import json
import typing

from PyQt6.QtCore import pyqtSignal

from controller.services.base_tcp_service import BaseTcpService
from controller.services.messaging import MessageMatcher
from controller.services.messaging.SocketMonitor import SocketMonitor


class NetworkService(BaseTcpService):
    connection_lost = pyqtSignal()

    def __init__(self, protocol):
        super().__init__(protocol)
        self._socket_monitor = SocketMonitor(self._protocol, self._socket, self._connection_lost)

    def _connection_lost(self):
        self._ready = False
        self.connection_lost.emit()

    def connect(self, address, port):
        self._protocol.reset_client_connection()
        super().connect(address, port)
        self._socket_monitor.set_socket(self._socket)
        self._socket_monitor.listen()

    def login(self, req_id, user_id, user_name, password):
        self._protocol.login_to_subspace(self._socket, user_id=user_id, user_name=user_name, password=password, req_id=req_id)

    def send_object(self, message_object):
        message = json.dumps(message_object)
        self.send_string(message)

    def send_string(self, message_string):
        self.send_bytes(message_string.encode("utf-8"))

    def send_bytes(self, message_bytes):
        try:
            self._protocol.send_all(self._socket, message_bytes)
        except Exception as e:
            self.close()
            self._connection_lost()
            raise e

    def add_message_listener(self, matcher: MessageMatcher, listener_callback: typing.Callable[[any], any], is_transient: bool = False):
        self._socket_monitor.add_listener(matcher, listener_callback, is_transient)

