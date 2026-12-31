# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

class SystemBuilder:
    def __init__(self):
        self.__addressbook_id = None
        self.__system_name = ""
        self.__ip_address = ""
        self.__remote_login_id = ""
        self.__user_id = ""
        self.__user_name = ""
        self.__password = ""

    def with_id(self, id_):
        if id_ is not None:
            self.__addressbook_id = id_
        return self

    def with_name(self, name):
        if name is not None:
            self.__system_name = name
        return self

    def with_ip_address(self, ip_address):
        if ip_address is not None:
            self.__ip_address = ip_address
        return self

    def with_remote_login_id(self, remote_login_id):
        if remote_login_id is not None:
            self.__remote_login_id = remote_login_id
        return self

    def with_user_id(self, user_id):
        if user_id is not None:
            self.__user_id = user_id
        return self

    def with_user_name(self, user_name):
        if user_name is not None:
            self.__user_name = user_name
        return self

    def with_password(self, password):
        if password is not None:
            self.__password = password
        return self

    def build(self):
        system = RemoteSystemDto()
        system.addressBookId = self.__addressbook_id
        system.systemName = self.__system_name
        system.ipAddress = self.__ip_address
        system.remoteLoginId = self.__remote_login_id
        system.userId = self.__user_id
        system.userName = self.__user_name
        system.password = self.__password
        return system


class RemoteSystemDto:

    def __init__(self):
        self.addressBookId = None
        self.systemName = ""
        self.ipAddress = ""
        self.remoteLoginId = ""
        self.userId = ""
        self.userName = ""
        self.password = ""
