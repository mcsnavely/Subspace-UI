# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from copy import deepcopy

from PyQt6.QtCore import QObject, pyqtSignal
from controller.data_transfer_objects.notification_model import NotificationBuilder


class NotificationModel(QObject):
    notification_model_changed = pyqtSignal()
    new_notifications_received = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.__contents = []
        self.__temporary = None

    def show_addressed_message_alert(self, count, notify=True):
        self.__temporary = (NotificationBuilder().with_id("local:addressed-messages")
                            .with_subject("Unread messages addressed to you")
                            .with_message("You have {} unread message(s) addressed to you. "
                                          "Open Messaging to read them.".format(count))
                            .with_unread(True).build())
        self.notification_model_changed.emit()
        if notify:
            self.new_notifications_received.emit()

    def dismiss_temporary_alert(self):
        self.__temporary = None
        self.notification_model_changed.emit()

    @property
    def temporary_alert(self):
        return deepcopy(self.__temporary)

    @property
    def contents(self) -> []:
        return deepcopy(self.__contents + ([self.__temporary] if self.__temporary is not None else []))

    @contents.setter
    def contents(self, value):
        self.__contents = value
        self.notification_model_changed.emit()
