# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6.QtCore import QObject, pyqtSignal


class AvatarsModel(QObject):
    """Base64 avatar images per session, keyed by the server's user id."""
    avatars_changed = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.__avatars = {}

    def get(self, session_id: str, user_id) -> str | None:
        return self.__avatars.get(session_id, {}).get(int(user_id)) if user_id not in (None, "") else None

    def user_ids(self, session_id: str) -> list:
        return list(self.__avatars.get(session_id, {}))

    def update(self, session_id: str, avatars: dict) -> None:
        self.__avatars.setdefault(session_id, {}).update(
            {int(user_id): avatar or None for user_id, avatar in avatars.items()})
        self.avatars_changed.emit(session_id)

    def clear(self, session_id: str) -> None:
        if self.__avatars.pop(session_id, None) is not None:
            self.avatars_changed.emit(session_id)
