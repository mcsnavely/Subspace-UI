# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from copy import deepcopy

from PyQt6.QtCore import QObject, pyqtSignal


class RegistrationFormModel(QObject):
    registration_form_received = pyqtSignal()
    registration_status_changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.__contents = {}
        self.__accepted = None
        self.__error_message = None

    @property
    def contents(self) -> {}:
        return deepcopy(self.__contents)

    @contents.setter
    def contents(self, value):
        self.__contents = value
        self.registration_form_received.emit()

    @property
    def is_accepted(self) -> bool:
        return self.__accepted

    @is_accepted.setter
    def is_accepted(self, accepted):
        self.__accepted = accepted
        if accepted:
            self.__error_message = None
        self.registration_status_changed.emit()

    @property
    def error_message(self):
        return self.__error_message

    @error_message.setter
    def error_message(self, message):
        self.__error_message = message
