# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import hashlib


class UserBuilder:
    def __init__(self):
        self.__id = ""
        self.__first_name = ""
        self.__last_name = ""
        self.__ip_address = ""
        self.__password = ""
        self.__first_log_in = ""
        self.__last_log_in = ""
        self.__exclude_from_lookup = False
        self.__banned = False
        self.__black_listed = False
        self.__assigned_role_ids = []

    def with_id(self, user_id):
        if user_id is not None:
            self.__id = user_id
        return self

    def with_first_name(self, first_name):
        if first_name is not None:
            self.__first_name = first_name
        return self

    def with_last_name(self, last_name):
        if last_name is not None:
            self.__last_name = last_name
        return self

    def with_password(self, password):
        if password is not None:
            self.__password = password
        return self

    def with_ip_address(self, ip_address):
        if ip_address is not None:
            self.__ip_address = ip_address
        return self

    def with_first_log_in(self, first_log_in):
        if first_log_in is not None:
            self.__first_log_in = first_log_in
        return self

    def with_last_log_in(self, last_log_in):
        if last_log_in is not None:
            self.__last_log_in = last_log_in
        return self

    def exclude_from_lookup(self, exclude_from_lookup):
        if exclude_from_lookup is not None:
            self.__exclude_from_lookup = exclude_from_lookup
        return self

    def banned(self, banned):
        if banned is not None:
            self.__banned = banned
        return self

    def black_listed(self, black_listed):
        if black_listed is not None:
            self.__black_listed = black_listed
        return self

    def with_role_ids(self, role_ids):
        if role_ids is not None:
            self.__assigned_role_ids = role_ids
        return self

    def reset(self):
        self.__init__()

    @staticmethod
    def hash_password(clear_password):
        # The server base64-encodes the hexadecimal digest, not the raw digest bytes.
        hash_text = hashlib.sha256(clear_password.encode("utf-8")).hexdigest()
        return base64.b64encode(hash_text.encode("ascii")).decode("ascii")

    def build(self):
        user = User()
        user.id = self.__id
        user.firstName = self.__first_name
        user.lastName = self.__last_name

        user.passwordHash = self.__password

        user.ipAddress = self.__ip_address
        user.firstLogIn = self.__first_log_in
        user.lastLogIn = self.__last_log_in
        user.excludeFromLookup = self.__exclude_from_lookup
        user.banned = self.__banned
        user.blackListed = self.__black_listed
        user.assignedRoleIds = self.__assigned_role_ids
        return user


class User:
    def __init__(self):
        self.id = ""
        self.firstName = ""
        self.lastName = ""
        self.passwordHash = ""
        self.ipAddress = ""
        self.firstLogIn = ""
        self.lastLogIn = ""
        self.excludeFromLookup = False
        self.banned = False
        self.blackListed = False
        self.assignedRoleIds = []
