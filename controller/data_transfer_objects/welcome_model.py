# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

FEED_CONTENT_TYPE = 4


class WelcomeAssetBuilder:
    def __init__(self):
        self.__id = ""
        self.__sequence = ""
        self.__content_type = ""
        self.__content = ""
        print("Welcome Asset Builder constructed.")

    def with_id(self, id_):
        if id_ is not None:
            self.__id = id_
            print(f"Id: {self.__id}")
        return self

    def with_sequence(self, seq):
        if seq is not None:
            self.__sequence = seq
            print(f"Sequence: {self.__sequence}")
        return self

    def with_content_type(self, content_type):
        if content_type is not None:
            self.__content_type = content_type
            print(f"Content Type: {self.__content_type}")
        return self

    def with_content(self, content):
        if content is not None:
            self.__content = content
            print(f"Welcome content: {len(self.__content)} characters")
        return self

    def reset(self):
        self.__init__()

    def build(self):
        print("Welcome Asset Builder building.")
        asset = WelcomeAsset()
        asset.id = self.__id
        asset.sequence = self.__sequence
        asset.content_type = self.__content_type
        asset.content = self.__content
        return asset


class WelcomeAsset:
    def __init__(self):
        self.id = ""
        self.sequence = ""
        self.content_type = ""
        self.content = ""
