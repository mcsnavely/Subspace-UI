# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

class PluginBuilder:
    def __init__(self):
        self.__id = ""
        self.__name = ""
        self.__version = ""
        self.__key = ""
        self.__description = ""

    def with_id(self, plugin_id):
        if plugin_id is not None:
            self.__id = plugin_id
        return self

    def with_name(self, name):
        if name is not None:
            self.__name = name
        return self

    def with_version(self, version):
        if version is not None:
            self.__version = version
        return self

    def with_key(self, key):
        if key is not None:
            self.__key = key
        return self

    def with_description(self, description):
        if description is not None:
            self.__description = description
        return self

    def build(self):
        p = PlugIn()
        p.id = self.__id
        p.name = self.__name
        p.version = self.__version
        p.key = self.__key
        p.description = self.__description
        return p


class PlugIn:
    def __init__(self):
        self.id = ""
        self.name = ""
        self.version = ""
        self.key = ""
        self.description = ""
