# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from copy import deepcopy

from PyQt6.QtCore import QObject, pyqtSignal


class MessagesModel(QObject):
    messages_model_changed = pyqtSignal()
    unread_state_changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.__contents = {}
        self.__unread_by_topic = None

    @property
    def unread_by_topic(self):
        return deepcopy(self.__unread_by_topic)

    @unread_by_topic.setter
    def unread_by_topic(self, value):
        self.__unread_by_topic = value
        self.unread_state_changed.emit()

    @property
    def contents(self) -> {}:
        return deepcopy(self.__contents)

    @contents.setter
    def contents(self, value):
        self.__contents = value
        self.messages_model_changed.emit()
