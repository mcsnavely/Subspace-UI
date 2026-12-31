# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from copy import deepcopy

from PyQt6.QtCore import QObject, pyqtSignal


class ChatModel(QObject):
    chat_model_changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.__created_rooms = []
        self.__joined_rooms = []
        self.__administrator_rooms = []
        self.__messages_by_room = {}
        self.__members_by_room = {}
        self.__last_read_message_ids = {}
        self.push_enabled = False
        self.is_administrator = False

    @property
    def created_rooms(self) -> list:
        return deepcopy(self.__created_rooms)

    @created_rooms.setter
    def created_rooms(self, rooms: list) -> None:
        self.__created_rooms = rooms or []
        self.chat_model_changed.emit()

    @property
    def joined_rooms(self) -> list:
        return deepcopy(self.__joined_rooms)

    @joined_rooms.setter
    def joined_rooms(self, rooms: list) -> None:
        self.__joined_rooms = rooms or []
        self.chat_model_changed.emit()

    @property
    def administrator_rooms(self) -> list:
        return deepcopy(self.__administrator_rooms)

    @administrator_rooms.setter
    def administrator_rooms(self, rooms: list) -> None:
        self.__administrator_rooms = rooms or []
        self.chat_model_changed.emit()

    def messages_for_room(self, room_key: str) -> list:
        return deepcopy(self.__messages_by_room.get(room_key, []))

    def set_messages_for_room(self, room_key: str, messages: list) -> None:
        self.__messages_by_room[room_key] = messages or []
        self.chat_model_changed.emit()

    def last_read_message_id_for_room(self, room_key: str) -> int:
        return self.__last_read_message_ids.get(room_key, 0)

    def set_last_read_message_id_for_room(self, room_key: str, message_id: int) -> None:
        self.__last_read_message_ids[room_key] = max(0, int(message_id))

    def append_messages_for_room(self, room_key: str, messages: list) -> None:
        current = self.__messages_by_room.setdefault(room_key, [])
        known_ids = {str(message.get("id")) for message in current}
        for message in messages or []:
            message_id = str(message.get("id"))
            if message_id not in known_ids:
                current.append(message)
                known_ids.add(message_id)
        current.sort(key=lambda message: (int(message.get("createdAtEpochMs", 0)), int(message.get("id", 0))))
        self.chat_model_changed.emit()

    def members_for_room(self, room_key: str) -> list:
        return deepcopy(self.__members_by_room.get(room_key, []))

    def set_members_for_room(self, room_key: str, members: list) -> None:
        self.__members_by_room[room_key] = members or []
        self.chat_model_changed.emit()

    def remove_room(self, room_key: str) -> None:
        self.__created_rooms = [room for room in self.__created_rooms if str(room["id"]) != room_key]
        self.__joined_rooms = [room for room in self.__joined_rooms if str(room["id"]) != room_key]
        self.__administrator_rooms = [
            room for room in self.__administrator_rooms if str(room["id"]) != room_key]
        self.__messages_by_room.pop(room_key, None)
        self.__members_by_room.pop(room_key, None)
        self.__last_read_message_ids.pop(room_key, None)
        self.chat_model_changed.emit()

    def clear(self) -> None:
        self.push_enabled = False
        self.is_administrator = False
        self.__created_rooms = []
        self.__joined_rooms = []
        self.__administrator_rooms = []
        self.__messages_by_room = {}
        self.__members_by_room = {}
        self.__last_read_message_ids = {}
        self.chat_model_changed.emit()
