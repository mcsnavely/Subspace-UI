# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import json
from datetime import datetime
from json import JSONDecodeError
from threading import Lock
from typing import List

from PyQt6.QtCore import QObject, pyqtSignal


class MessageWrapper(QObject):
    id_count = 0

    def __init__(self, connected_system_name, raw_message, is_incoming):
        super().__init__()

        if isinstance(connected_system_name, bytes):
            connected_system_name = connected_system_name.decode("utf-8")

        if len(raw_message) > 15000:
            raw_message = "..."
        elif isinstance(raw_message, bytes):
            raw_message = raw_message.decode("utf-8")

        self.__id = MessageWrapper.id_count
        MessageWrapper.id_count += 1
        self.__timestamp = datetime.now()
        self.__connected_system_name = connected_system_name
        self.__raw_message = raw_message
        self.__is_incoming = is_incoming

        try:
            self.__parsed_message = json.loads(raw_message)
        except Exception as e:
            self.__parsed_message = None

    @property
    def raw_message(self):
        return self.__raw_message

    @property
    def id(self):
        return self.__id

    @property
    def timestamp(self):
        return self.__timestamp

    @property
    def connected_system_name(self):
        return self.__connected_system_name

    @property
    def is_incoming(self):
        return self.__is_incoming

    @property
    def parsed_message(self):
        return self.__parsed_message


class MessageContainer(QObject):
    network_messages_changed = pyqtSignal()

    def __init__(self, max_messages=200):
        super().__init__()
        self.__lock = Lock()
        self._max_message_count = max_messages
        self._id_to_message_map = {}

    @staticmethod
    def _apply_limit(limit, array):
        if limit > 0:
            while len(array) > limit:
                del array[0]
        return array

    def add_message(self, raw_message, connected_system_name, is_incoming):
        self.__lock.acquire()

        try:
            message = MessageWrapper(connected_system_name, raw_message, is_incoming)
            self._id_to_message_map[message.id] = message

            while len(self._id_to_message_map) > self._max_message_count:
                lowest_id = None
                for key, value in self._id_to_message_map.items():
                    if lowest_id is None:
                        lowest_id = key
                        continue

                    if lowest_id > key:
                        lowest_id = key

                if lowest_id is not None:
                    del self._id_to_message_map[lowest_id]

        except Exception as e:
            print("add_message FAILED:", type(e).__name__)
        finally:
            self.__lock.release()

    def remove_message(self, id):
        self.__lock.acquire()

        try:
            for key, value in self._id_to_message_map.items():
                if key == id:
                    del self._id_to_message_map[key]
                    break
        finally:
            self.__lock.release()

    def get_messages(self, limit=-1) -> List[MessageWrapper]:
        self.__lock.acquire()
        result: List[MessageWrapper] = []

        try:
            for key, value in self._id_to_message_map.items():
                result.append(value)
            sorted(result, key=lambda msg: msg.timestamp)
            return MessageContainer._apply_limit(limit, result)
        finally:
            self.__lock.release()

    def search(self, message_filter, limit=-1) -> List[MessageWrapper]:
        self.__lock.acquire()
        result: List[MessageWrapper] = []

        try:
            if message_filter is None:
                return result

            for key, msg_wrapper in self._id_to_message_map.items():
                try:
                    msg_dict = json.loads(msg_wrapper.raw_message)
                    if message_filter.match_all(msg_dict):
                        result.append(msg_wrapper)
                except JSONDecodeError as e:
                    continue

            sorted(result, key=lambda msg: msg.timestamp)
            return MessageContainer._apply_limit(limit, result)
        finally:
            self.__lock.release()

    def group(self, field_name_to_match, limit=-1) -> []:
        """
            Group requests and responses returning a list of tuples (req/resp)
            There will be, at most 1 response to 1 request.  Unmatched items will appear in the correct position with
            their corresponding tuple position set to None.
        """
        messages = self.get_messages(limit=limit)
        self.__lock.acquire()
        resulting_tuples = []

        try:
            unmatched_messages = []
            # match request id's (outgoing / incoming).  The list is already sorted by timestamp.
            for wrapped_message in messages:
                if wrapped_message.parsed_message is None or field_name_to_match not in wrapped_message.parsed_message:
                    resulting_tuples.append((None, wrapped_message) if wrapped_message.is_incoming else (wrapped_message, None))
                    continue

                i = 0
                found_match = False
                for unmatched_message in unmatched_messages:
                    if unmatched_message.parsed_message[field_name_to_match] == wrapped_message.parsed_message[field_name_to_match]:
                        if unmatched_message.is_incoming == wrapped_message.is_incoming:
                            i += 1
                            continue
                        found_match = True
                        break
                    i += 1

                if found_match:
                    if wrapped_message.is_incoming:
                        resulting_tuples.append((unmatched_messages[i], wrapped_message))
                    else:
                        resulting_tuples.append((wrapped_message, unmatched_messages[i]))
                    unmatched_messages.pop(i)
                else:
                    unmatched_messages.append(wrapped_message)

            if len(unmatched_messages) > 0:
                for unmatched_message in unmatched_messages:
                    resulting_tuples.append((None, unmatched_message) if unmatched_message.is_incoming else (unmatched_message, None))

            result = []
            for _tuple in resulting_tuples:
                if _tuple[0] is not None:
                    result.insert(0, _tuple[0])
                if _tuple[1] is not None:
                    result.insert(0, _tuple[1])

            return result
        except Exception as e:
            print("exception grouping:", type(e).__name__)
        finally:
            self.__lock.release()
