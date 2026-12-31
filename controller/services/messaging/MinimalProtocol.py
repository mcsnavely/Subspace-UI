# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from enum import Enum


class Phase(Enum):
    KEY_EXCHANGE_SERVER = 1
    KEY_EXCHANGE_CLIENT = 2
    SHARED_SECRET = 3
    COMPLETE = 4


class MinimalProtocol:

    def __init__(self):
        super().__init__()

    def recv_all(self, socket):
        buf = socket.recv(4096)
        return buf.decode("utf-8")
