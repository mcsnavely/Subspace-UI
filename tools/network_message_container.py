import json
from datetime import datetime
from json import JSONDecodeError
from threading import Lock

from PyQt5.QtCore import QObject, pyqtSignal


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


class MessageContainer(QObject):
    network_messages_changed = pyqtSignal()

    def __init__(self, max_messages=200):
        super().__init__()
        self.__lock = Lock()
        self._max_message_count = max_messages
        self._id_to_message_map = {}

    def add_message(self, raw_message, connected_system_name, is_incoming):
        self.__lock.acquire()
        # print("ACQUIRE lock (add message)")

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

            # self.network_messages_changed.emit()
        except Exception as e:
            print("add_message FAILED:", e, raw_message)
        finally:
            self.__lock.release()
            # print("RELEASE lock")

    def remove_message(self, id):
        self.__lock.acquire()
        # print("ACQUIRE lock (remove message)")

        try:
            for key, value in self._id_to_message_map.items():
                if key == id:
                    del self._id_to_message_map[key]
                    break
        finally:
            self.__lock.release()
            # print("RELEASE lock")

    def get_messages(self, limit=-1) -> []:
        self.__lock.acquire()
        # print("ACQUIRE lock (get messages)")

        try:
            result = []
            for key, value in self._id_to_message_map.items():
                result.append(value)
            sorted(result, key=lambda msg: msg.timestamp)
            return MessageContainer._apply_limit(limit, result)
        finally:
            self.__lock.release()
            # print("RELEASE lock")

    def search(self, message_filter, limit=-1):
        self.__lock.acquire()
        # print("ACQUIRE lock (search)")

        try:
            if message_filter is None:
                return None

            result = []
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
            # print("RELEASE lock")

    @staticmethod
    def _apply_limit(limit, array):
        if limit > 0:
            while len(array) > limit:
                del array[0]
        return array
