# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import unittest

from controller.data_transfer_objects.user_role_model import RoleBuilder


class TestUserRoleModel(unittest.TestCase):

    def test_instantiate_builder(self):
        builder = RoleBuilder()
        self.assertIsNotNone(builder)

    def test_instantiate_build_with_defaults(self):
        role = RoleBuilder() \
            .with_id("") \
            .with_name("") \
            .with_date_created("") \
            .enabled(False)\
            .super_admin(False)\
            .view_props(False)\
            .edit_props(False)\
            .view_feeds(False)\
            .subscribe_feeds(False)\
            .view_messages(False)\
            .post_messages(False)\
            .view_users(False)\
            .chat_rooms(False)\
            .six_degrees(False)\
            .user_lookup(False)\
            .all_plugins(False)\
            .connect_remotely(False)\
            .limit_conn_time(False)\
            .minutes_limit("")\
            .limit_daily_conns(False)\
            .max_daily_conns("")\
            .accessible_plugins([])\
            .build()

        self.assertIsNotNone(role)
        self.assertEqual(role.id, "")
        self.assertEqual(role.name, "")
        self.assertEqual(role.dateCreated, "")
        self.assertEqual(role.enabled, False)
        self.assertEqual(role.superAdmin, False)
        self.assertEqual(role.viewProps, False)
        self.assertEqual(role.editProps, False)
        self.assertEqual(role.viewFeeds, False)
        self.assertEqual(role.subscribeFeeds, False)
        self.assertEqual(role.viewMessages, False)
        self.assertEqual(role.postMessages, False)
        self.assertEqual(role.viewUsers, False)
        self.assertEqual(role.chatRooms, False)
        self.assertEqual(role.sixDegrees, False)
        self.assertEqual(role.userLookup, False)
        self.assertEqual(role.allPlugins, False)
        self.assertEqual(role.connectRemotely, False)
        self.assertEqual(role.limitConnTime, False)
        self.assertEqual(role.minutesLimit, "")
        self.assertEqual(role.limitDailyConns, False)
        self.assertEqual(role.maxDailyConns, "")
        self.assertEqual(role.accessiblePlugins, [])

    def test_instantiate_build_with_data(self):
        role = RoleBuilder() \
            .with_id("1") \
            .with_name("Guest") \
            .with_date_created("123") \
            .enabled(True)\
            .super_admin(True)\
            .view_props(True)\
            .edit_props(True)\
            .view_feeds(True)\
            .subscribe_feeds(True)\
            .view_messages(True)\
            .post_messages(True)\
            .view_users(True)\
            .chat_rooms(True)\
            .six_degrees(True)\
            .user_lookup(True)\
            .all_plugins(True)\
            .connect_remotely(True)\
            .limit_conn_time(True)\
            .minutes_limit("10")\
            .limit_daily_conns(True)\
            .max_daily_conns("1")\
            .accessible_plugins(["1", "2", "3"])\
            .build()

        self.assertIsNotNone(role)
        self.assertEqual(role.id, "1")
        self.assertEqual(role.name, "Guest")
        self.assertEqual(role.dateCreated, "123")
        self.assertEqual(role.enabled, True)
        self.assertEqual(role.superAdmin, True)
        self.assertEqual(role.viewProps, True)
        self.assertEqual(role.editProps, True)
        self.assertEqual(role.viewFeeds, True)
        self.assertEqual(role.subscribeFeeds, True)
        self.assertEqual(role.viewMessages, True)
        self.assertEqual(role.postMessages, True)
        self.assertEqual(role.viewUsers, True)
        self.assertEqual(role.chatRooms, True)
        self.assertEqual(role.sixDegrees, True)
        self.assertEqual(role.userLookup, True)
        self.assertEqual(role.allPlugins, True)
        self.assertEqual(role.connectRemotely, True)
        self.assertEqual(role.limitConnTime, True)
        self.assertEqual(role.minutesLimit, "10")
        self.assertEqual(role.limitDailyConns, True)
        self.assertEqual(role.maxDailyConns, "1")
        self.assertEqual(role.accessiblePlugins, ["1", "2", "3"])

    def test_instantiate_build_with_none(self):
        role = RoleBuilder() \
            .with_id(None) \
            .with_name(None) \
            .with_date_created(None) \
            .enabled(None)\
            .super_admin(None)\
            .view_props(None)\
            .edit_props(None)\
            .view_feeds(None)\
            .subscribe_feeds(None)\
            .view_messages(None)\
            .post_messages(None)\
            .view_users(None)\
            .chat_rooms(None)\
            .six_degrees(None)\
            .user_lookup(None)\
            .all_plugins(None)\
            .connect_remotely(None)\
            .limit_conn_time(None)\
            .minutes_limit(None)\
            .limit_daily_conns(None)\
            .max_daily_conns(None)\
            .accessible_plugins(None)\
            .build()

        self.assertIsNotNone(role)
        self.assertEqual(role.id, "")
        self.assertEqual(role.name, "")
        self.assertEqual(role.dateCreated, "")
        self.assertEqual(role.enabled, False)
        self.assertEqual(role.superAdmin, False)
        self.assertEqual(role.viewProps, False)
        self.assertEqual(role.editProps, False)
        self.assertEqual(role.viewFeeds, False)
        self.assertEqual(role.subscribeFeeds, False)
        self.assertEqual(role.viewMessages, False)
        self.assertEqual(role.postMessages, False)
        self.assertEqual(role.viewUsers, False)
        self.assertEqual(role.chatRooms, False)
        self.assertEqual(role.sixDegrees, False)
        self.assertEqual(role.userLookup, False)
        self.assertEqual(role.allPlugins, False)
        self.assertEqual(role.connectRemotely, False)
        self.assertEqual(role.limitConnTime, False)
        self.assertEqual(role.minutesLimit, "")
        self.assertEqual(role.limitDailyConns, False)
        self.assertEqual(role.maxDailyConns, "")
        self.assertEqual(role.accessiblePlugins, [])

    if __name__ == "__main__":
        unittest.main()
