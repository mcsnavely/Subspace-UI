# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json
from copy import deepcopy
from json import JSONDecodeError


# field_name can be a path:  message.payload.message or message.payload.sql_result.error_message

class MessageMatcherBuilder:

    def __init__(self, decode_message):
        self.__decode_message = decode_message
        self.__match_definitions = []  # field name, field value
        self.__field_names_to_decode = []
        self.__field_names_to_unmarshal = []

    def decode(self, field_name):
        self.__field_names_to_decode.append(field_name)
        return self

    def unmarshal(self, field_name):
        self.__field_names_to_unmarshal.append(field_name)
        return self

    def decode_and_unmarshal(self, field_name):
        self.__field_names_to_decode.append(field_name)
        self.__field_names_to_unmarshal.append(field_name)
        return self

    def having(self, field_name, field_value):
        self.__match_definitions.append((field_name, field_value))
        return self

    def build(self):
        mm = MessageMatcher(self.__decode_message, self.__match_definitions, self.__field_names_to_decode,
                            self.__field_names_to_unmarshal)
        return mm


class MessageMatcher:

    def __init__(self, decode_message, match_definitions, field_names_to_decode, field_names_to_unmarshal):
        self.__decode_message = decode_message # if True then message string should be decoded before unmarshalling
        self.__match_definitions = match_definitions  # field path.name, field value
        self.__field_names_to_decode = field_names_to_decode  # decode these fields
        self.__field_names_to_unmarshal = field_names_to_unmarshal  # unmarshal these fields

    def matches(self, message, parsed_message=None) -> bool:
        if message is None or len(message) < 2:
            return False

        try:
            if self.__decode_message:
                message = base64.b64decode(message).decode('utf-8')
                parsed_message = None
            message = json.loads(message) if parsed_message is None else parsed_message
            if self.__field_names_to_decode or self.__field_names_to_unmarshal:
                message = deepcopy(message)

            self.__decode_and_unmarshal_all(message)

            # now process matches
            for match_def in self.__match_definitions:
                match_field_path_with_name = match_def[0]
                match_field_value = match_def[1]

                name_nodes = match_field_path_with_name.split(".")
                container = MessageMatcher.__find_container(message, name_nodes)

                # container can either be an object or dictionary...
                if type(container) is dict:
                    if container[name_nodes[len(name_nodes) - 1]] != match_field_value:
                        return False
                else:
                    if getattr(container, name_nodes[len(name_nodes) - 1]) != match_field_value:
                        return False

            return True
        except (KeyError, JSONDecodeError) as e:
            return False

    def __decode_and_unmarshal_all(self, message):
        # sort field names by number of dots in the name (path)
        self.__field_names_to_decode.sort(key=lambda name_path: name_path.count("."))
        self.__field_names_to_unmarshal.sort(key=lambda name_path: name_path.count("."))

        # decode all fields unmarshalling those that need it and replace original value with the result
        for decode_field_name in self.__field_names_to_decode:
            name_nodes = decode_field_name.split(".")
            container = MessageMatcher.__find_container(message, name_nodes)

            # Base64 DeCode...
            value_to_decode = MessageMatcher.__get_field_value(container, name_nodes[len(name_nodes) - 1])
            decoded_value = base64.b64decode(value_to_decode).decode('utf-8')
            MessageMatcher.__set_field_value(container, name_nodes[len(name_nodes) - 1], decoded_value)

            # Unmarshal to json map...
            if decode_field_name in self.__field_names_to_unmarshal:
                MessageMatcher.__set_field_value(container, name_nodes[len(name_nodes) - 1], json.loads(decoded_value))

        # run through the remaining fields to unmarshal replacing the value with the result
        remaining_names_to_unmarshal = \
            [x for x in self.__field_names_to_unmarshal if x not in self.__field_names_to_decode]
        for unmarshal_field_name in remaining_names_to_unmarshal:
            name_nodes = unmarshal_field_name.split(".")
            container = MessageMatcher.__find_container(message, name_nodes)

            # Unmarshal to json map...
            value_to_unmarshal = MessageMatcher.__get_field_value(container, name_nodes[len(name_nodes) - 1])
            unmarshalled = json.loads(value_to_unmarshal)
            MessageMatcher.__set_field_value(container, name_nodes[len(name_nodes) - 1], unmarshalled)

    @staticmethod
    def __find_container(starting_container, field_name_nodes):
        # get to the right containing object
        container = starting_container
        for node in field_name_nodes[:-1]:
            container = container[node]
        return container

    @staticmethod
    def __get_field_value(container, field_name):
        if type(container) is dict:
            return container[field_name]
        return getattr(container, field_name)

    @staticmethod
    def __set_field_value(container, field_name, value):
        if type(container) is dict:
            container[field_name] = value
            return
        setattr(container, field_name, value)
