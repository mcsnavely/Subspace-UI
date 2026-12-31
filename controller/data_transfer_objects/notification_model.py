# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json


class NotificationBuilder:
    def __init__(self):
        self.__id = ""
        self.__subject = ""
        self.__unread = ""
        self.__from_name = ""
        self.__message = ""

    def with_id(self, plugin_id):
        if plugin_id is not None:
            self.__id = plugin_id
        return self

    def with_subject(self, subject):
        if subject is not None:
            self.__subject = subject
        return self

    def with_unread(self, unread):
        if unread is not None:
            self.__unread = unread
        return self

    def with_from_name(self, from_name):
        if from_name is not None:
            self.__from_name = from_name
        return self

    def with_message(self, message):
        if message is not None:
            self.__message = message
        return self

    def build(self):
        n = Notification()
        n.id = self.__id
        n.subject = self.__subject
        n.unread = self.__unread
        n.from_name = self.__from_name
        if self.__message.startswith("EncodedObject:"):
            decoded_msg = base64.b64decode(self.__message[len("EncodedObject:"):]).decode("utf-8")
            decoded_msg = json.loads(decoded_msg)

            for kv_dict in decoded_msg["form"]["fields"]:
                n.message += kv_dict["name"] + ": " + str(kv_dict["value"]) + "\n\n"
        else:
            n.message = self.__message

        return n


class Notification:
    def __init__(self):
        self.id = ""
        self.subject = ""
        self.unread = ""
        self.from_name = ""
        self.message = ""
