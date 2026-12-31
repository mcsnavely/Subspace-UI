# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

class RoleBuilder:
    def __init__(self):
        self.__id = ""
        self.__name = ""
        self.__enabled = False
        self.__date_created = ""
        self.__super_admin = False
        self.__view_props = False
        self.__edit_props = False
        self.__view_feeds = False
        self.__subscribe_feeds = False
        self.__post_to_feed = False
        self.__view_messages = False
        self.__post_messages = False
        self.__view_users = False
        self.__chat_rooms = False
        self.__six_degrees = False
        self.__user_lookup = False
        self.__all_plugins = False
        self.__connect_remotely = False
        self.__upload_files = False
        self.__download_files = False
        self.__view_files = False
        self.__limit_conn_time = False
        self.__minutes_limit = ""
        self.__limit_daily_conns = False
        self.__max_daily_conns = ""
        self.__accessible_plugins = []

    def with_id(self, id_):
        if id_ is not None:
            self.__id = id_
        return self

    def with_name(self, name):
        if name is not None:
            self.__name = name
        return self

    def enabled(self, enabled):
        if enabled is not None:
            self.__enabled = enabled
        return self

    def with_date_created(self, created):
        if created is not None:
            self.__date_created = created
        return self

    def super_admin(self, super_admin):
        if super_admin is not None:
            self.__super_admin = super_admin
        return self

    def view_props(self, view_props):
        if view_props is not None:
            self.__view_props = view_props
        return self

    def edit_props(self, edit_props):
        if edit_props is not None:
            self.__edit_props = edit_props
        return self

    def view_feeds(self, view_feeds):
        if view_feeds is not None:
            self.__view_feeds = view_feeds
        return self

    def subscribe_feeds(self, subscribe_feeds):
        if subscribe_feeds is not None:
            self.__subscribe_feeds = subscribe_feeds
        return self

    def post_to_feed(self, post_to_feed):
        if post_to_feed is not None:
            self.__post_to_feed = post_to_feed
        return self

    def view_messages(self, view_messages):
        if view_messages is not None:
            self.__view_messages = view_messages
        return self

    def post_messages(self, post_messages):
        if post_messages is not None:
            self.__post_messages = post_messages
        return self

    def view_users(self, view_users):
        if view_users is not None:
            self.__view_users = view_users
        return self

    def chat_rooms(self, chat_rooms):
        if chat_rooms is not None:
            self.__chat_rooms = chat_rooms
        return self

    def six_degrees(self, six_degrees):
        if six_degrees is not None:
            self.__six_degrees = six_degrees
        return self

    def user_lookup(self, user_lookup):
        if user_lookup is not None:
            self.__user_lookup = user_lookup
        return self

    def all_plugins(self, all_plugins):
        if all_plugins is not None:
            self.__all_plugins = all_plugins
        return self

    def connect_remotely(self, connect_remotely):
        if connect_remotely is not None:
            self.__connect_remotely = connect_remotely
        return self

    def limit_conn_time(self, limit_conn_time):
        if limit_conn_time is not None:
            self.__limit_conn_time = limit_conn_time
        return self

    def upload_files(self, value):
        if value is not None:
            self.__upload_files = value
        return self

    def download_files(self, value):
        if value is not None:
            self.__download_files = value
        return self

    def view_files(self, value):
        if value is not None:
            self.__view_files = value
        return self

    def minutes_limit(self, minutes_limit):
        if minutes_limit is not None:
            self.__minutes_limit = minutes_limit
        return self

    def limit_daily_conns(self, limit_daily_conns):
        if limit_daily_conns is not None:
            self.__limit_daily_conns = limit_daily_conns
        return self

    def max_daily_conns(self, max_daily_conns):
        if max_daily_conns is not None:
            self.__max_daily_conns = max_daily_conns
        return self

    def accessible_plugins(self, accessible_plugins):
        if accessible_plugins is None:
            self.__accessible_plugins = []
        else:
            self.__accessible_plugins = accessible_plugins
        return self

    def build(self):
        role = Role()
        role.id = self.__id
        role.name = self.__name
        role.enabled = self.__enabled
        role.dateCreated = self.__date_created
        role.superAdmin = self.__super_admin
        role.viewProps = self.__view_props
        role.editProps = self.__edit_props
        role.viewFeeds = self.__view_feeds
        role.subscribeFeeds = self.__subscribe_feeds
        role.postToFeed = self.__post_to_feed
        role.viewMessages = self.__view_messages
        role.postMessages = self.__post_messages
        role.viewUsers = self.__view_users
        role.chatRooms = self.__chat_rooms
        role.sixDegrees = self.__six_degrees
        role.userLookup = self.__user_lookup
        role.allPlugins = self.__all_plugins
        role.connectRemotely = self.__connect_remotely
        role.uploadFiles = self.__upload_files
        role.downloadFiles = self.__download_files
        role.viewFiles = self.__view_files
        role.limitConnTime = self.__limit_conn_time
        role.minutesLimit = self.__minutes_limit
        role.limitDailyConns = self.__limit_daily_conns
        role.maxDailyConns = self.__max_daily_conns
        role.accessiblePlugins = self.__accessible_plugins
        return role


class Role:
    def __init__(self):
        self.id = ""
        self.name = ""
        self.enabled = ""
        self.dateCreated = ""
        self.superAdmin = False
        self.viewProps = False
        self.editProps = False
        self.viewFeeds = False
        self.subscribeFeeds = False
        self.postToFeed = False
        self.viewMessages = False
        self.postMessages = False
        self.viewUsers = False
        self.chatRooms = False
        self.sixDegrees = False
        self.userLookup = False
        self.allPlugins = False
        self.connectRemotely = False
        self.uploadFiles = False
        self.downloadFiles = False
        self.viewFiles = False
        self.limitConnTime = False
        self.minutesLimit = ""
        self.limitDailyConns = False
        self.maxDailyConns = ""
        self.accessiblePlugins = []
