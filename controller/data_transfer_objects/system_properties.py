# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

class SystemPropertiesBuilder:
    default_tuple = (-1, "")

    def __init__(self):
        self.__group_id = 0
        self.__system_name = self.default_tuple
        self.__description = self.default_tuple
        self.__system_information = self.default_tuple
        self.__system_banner = self.default_tuple

        self.__owner_name = self.default_tuple
        self.__owner_avatar = self.default_tuple

    def with_group_id(self, group_id):
        self.__group_id = group_id
        return self

    def with_system_name(self, item_id, name):
        if name is not None:
            self.__system_name = (item_id, name)
        return self

    def with_description(self, item_id, description):
        if description is not None:
            self.__description = (item_id, description)
        return self

    def with_system_information(self, item_id, info):
        if info is not None:
            self.__system_information = (item_id, info)
        return self

    def with_system_banner(self, item_id, banner):
        self.__system_banner = (item_id, banner)
        return self

    def with_owner_name(self, item_id, name):
        if name is not None:
            self.__owner_name = (item_id, name)
        return self

    def with_owner_avatar(self, item_id, avatar):
        self.__owner_avatar = (item_id, avatar)
        return self

    def reset(self):
        self.__init__()

    def build(self):
        sp = SystemProperties(self.__group_id)
        sp.set_system_name(*self.__system_name)
        sp.set_description(*self.__description)
        sp.set_system_information(*self.__system_information)
        sp.set_system_banner(*self.__system_banner)
        sp.set_owner_name(*self.__owner_name)
        sp.set_owner_avatar(*self.__owner_avatar)
        return sp


class SystemProperties:
    def __init__(self, group_id=0):
        self.group_id = group_id
        self.__system_name = SystemPropertiesBuilder.default_tuple
        self.__description = SystemPropertiesBuilder.default_tuple
        self.__system_information = SystemPropertiesBuilder.default_tuple
        self.__system_banner = SystemPropertiesBuilder.default_tuple

        self.__owner_name = SystemPropertiesBuilder.default_tuple
        self.__owner_avatar = SystemPropertiesBuilder.default_tuple

    def set_system_name(self, item_id, name):
        self.__system_name = (item_id, name)

    def get_system_name(self):
        return self.__system_name

    def set_description(self, item_id, description):
        self.__description = (item_id, description)

    def get_description(self):
        return self.__description

    def set_system_information(self, item_id, system_information):
        self.__system_information = (item_id, system_information)

    def get_system_information(self):
        return self.__system_information

    def set_system_banner(self, item_id, system_banner):
        self.__system_banner = (item_id, system_banner)

    def get_system_banner(self):
        return self.__system_banner

    def set_owner_name(self, item_id, owner_name):
        self.__owner_name = (item_id, owner_name)

    def get_owner_name(self):
        return self.__owner_name

    def set_owner_avatar(self, item_id, owner_avatar):
        self.__owner_avatar = (item_id, owner_avatar)

    def get_owner_avatar(self):
        return self.__owner_avatar
