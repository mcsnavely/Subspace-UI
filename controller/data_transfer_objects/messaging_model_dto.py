# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

class TopicBuilder:
    def __init__(self):
        self.__id = ""
        self.__name = ""
        self.__requiresRoleId = ""
        print("Topic Builder constructed.")

    def with_id(self, id_):
        if id_ is not None:
            self.__id = id_
            print(f"Id: {self.__id}")
        return self

    def with_name(self, name):
        if name is not None:
            self.__name = name
            print(f"Name: {self.__name}")
        return self

    def with_requires_role_id(self, requires_role_id):
        if requires_role_id is not None:
            self.__requiresRoleId = requires_role_id
            print(f"Requires Role ID: {self.__requiresRoleId}")
        return self

    def reset(self):
        self.__init__()

    def build(self):
        print("Topic Builder building.")
        topic = Topic()
        topic.id = self.__id
        topic.name = self.__name
        topic.requiresRoleId = self.__requiresRoleId
        return topic


class Topic:
    def __init__(self):
        self.id = ""
        self.name = ""
        self.requiresRoleId = ""
