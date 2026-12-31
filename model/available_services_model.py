# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from copy import deepcopy

from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot, QMetaObject, Qt


class AvailableServicesModel(QObject):
    available_services_model_changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.__contents = {}

    @property
    def contents(self) -> {}:
        return deepcopy(self.__contents)

    @contents.setter
    def contents(self, value):
        self.__contents = value
        # Emit from the model's thread so UI listeners update reliably.
        QMetaObject.invokeMethod(self, "_emit_changed", Qt.ConnectionType.QueuedConnection)

    @pyqtSlot()
    def _emit_changed(self):
        self.available_services_model_changed.emit()
