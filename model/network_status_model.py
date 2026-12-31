# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6.QtCore import pyqtSignal, QObject


class NetworkStatusModel(QObject):
    network_status_model_changed = pyqtSignal(object)

    def __init__(self):
        super().__init__()
        self.__connected = False

    @property
    def connected(self):
        return self.__connected

    @connected.setter
    def connected(self, value):
        if value != self.__connected:
            self.__connected = value
            self.network_status_model_changed.emit(None)

