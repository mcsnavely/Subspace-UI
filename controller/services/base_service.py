# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import typing

from PyQt6.QtCore import QObject

from controller.services.messaging import MessageMatcher
from controller.services.network_service import NetworkService


class BaseService(QObject):

    def __init__(self, local_network_service: NetworkService):
        super().__init__()
        self._local_network = local_network_service

    def add_message_listener(self, matcher: MessageMatcher, listener_callback: typing.Callable[[any], any]):
        self._local_network.add_message_listener(matcher, listener_callback)

    @property
    def network(self) -> NetworkService:
        return self._local_network

