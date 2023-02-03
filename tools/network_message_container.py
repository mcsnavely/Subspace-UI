import json
from datetime import datetime
from json import JSONDecodeError

from PyQt5.QtCore import QObject


class MessageWrapper(QObject):
    id_count = 0

    def __init__(self, connected_system_name, raw_message):
        super().__init__()
        self.__id = MessageWrapper.id_count
        MessageWrapper.id_count += 1
        self.__timestamp = datetime.now()
        self.__connected_system_name = connected_system_name
        self.__raw_message = raw_message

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


class MessageContainer(QObject):

    def __init__(self, max_messages=200):
        super().__init__()
        self._max_message_count = max_messages
        self._id_to_message_map = {}

    def add_message(self, raw_message, connected_system_name):
        message = MessageWrapper(connected_system_name, raw_message)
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

    def remove_message(self, id):
        for key, value in self._id_to_message_map.items():
            if key == id:
                del self._id_to_message_map[key]
                break

    def get_messages(self, limit=-1) -> []:
        result = []
        for key, value in self._id_to_message_map.items():
            result.append(value)
        sorted(result, key=lambda msg: msg.timestamp)
        return MessageContainer._apply_limit(limit, result)

    def search(self, filter, limit=-1):
        if filter is None:
            return None

        result = []
        for key, msg_wrapper in self._id_to_message_map.items():
            try:
                msg_dict = json.loads(msg_wrapper.raw_message)
                if filter.match_all(msg_dict):
                    result.append(msg_wrapper)
            except JSONDecodeError as e:
                continue

        sorted(result, key=lambda msg: msg.timestamp)
        return MessageContainer._apply_limit(limit, result)

    @staticmethod
    def _apply_limit(limit, array):
        if limit > 0:
            while len(array) > limit:
                del array[0]
        return array




