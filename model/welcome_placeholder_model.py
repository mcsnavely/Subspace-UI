# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from typing import Dict

from PyQt6.QtCore import pyqtSignal, QObject


class WelcomePlaceholderModel(QObject):
    """Cached {{placeholder}} name -> value map used by the welcome editor."""
    welcome_placeholder_model_changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.__contents: Dict[str, str] = {}
        self.__loaded = False
        self.__available = True

    @property
    def contents(self) -> Dict[str, str]:
        return dict(self.__contents)

    @contents.setter
    def contents(self, value: Dict[str, str]):
        self.__contents = dict(value or {})
        self.__loaded = True
        self.__available = True
        self.welcome_placeholder_model_changed.emit()

    @property
    def loaded(self) -> bool:
        return self.__loaded

    @property
    def available(self) -> bool:
        """False when the server could not supply placeholders (e.g. it predates the feature)."""
        return self.__available

    def set_unavailable(self) -> None:
        self.__contents = {}
        self.__loaded = True
        self.__available = False
        self.welcome_placeholder_model_changed.emit()

    def invalidate(self) -> None:
        self.__loaded = False

    def clear(self) -> None:
        self.__contents = {}
        self.__loaded = False
        self.__available = True
        self.welcome_placeholder_model_changed.emit()
