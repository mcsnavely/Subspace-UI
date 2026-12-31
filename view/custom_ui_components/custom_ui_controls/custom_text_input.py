# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtWidgets


class AutoClearingLineInput(QtWidgets.QLineEdit):
    def __init__(self, parent=None, initial_text=None):
        super().__init__(parent)
        self.__initial_text = initial_text
        self.setText(self.__initial_text)

    def focusInEvent(self, event) -> None:
        if self.text() == self.__initial_text:
            self.clear()
        super().focusInEvent(event)

    def focusOutEvent(self, event) -> None:
        if len(self.text()) < 1:
            self.setText(self.__initial_text)
        super().focusOutEvent(event)

