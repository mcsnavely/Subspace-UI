# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

class SearchDtoBuilder:
    def __init__(self):
        self.__responding_ip = ""
        self.__responding_system_name = ""
        self.__matching_ips = []

    def with_responding_ip(self, ip):
        if ip is not None:
            self.__responding_ip = ip
        return self

    def with_responding_system_name(self, name):
        if name is not None:
            self.__responding_system_name = name
        return self

    def with_matches(self, matches):
        if matches is None:
            self.__matching_ips = []
        else:
            self.__matching_ips = matches
        return self

    def build(self):
        dto = SearchDto()
        dto.responding_ip = self.__responding_ip
        dto.responding_system_name = self.__responding_system_name
        dto.matching_ips = self.__matching_ips
        return dto


class SearchDto:

    def __init__(self):
        super().__init__()
        self.responding_ip = ""
        self.responding_system_name = ""
        self.matching_ips = []

