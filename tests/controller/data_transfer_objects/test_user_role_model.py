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
        self.assertEqual(role.Id, "")
        self.assertEqual(role.Name, "")
        self.assertEqual(role.DateCreated, "")
        self.assertEqual(role.Enabled, False)
        self.assertEqual(role.SuperAdmin, False)
        self.assertEqual(role.ViewProps, False)
        self.assertEqual(role.EditProps, False)
        self.assertEqual(role.ViewFeeds, False)
        self.assertEqual(role.SubscribeFeeds, False)
        self.assertEqual(role.ViewMessages, False)
        self.assertEqual(role.PostMessages, False)
        self.assertEqual(role.UserLookup, False)
        self.assertEqual(role.AllPlugins, False)
        self.assertEqual(role.ConnectRemotely, False)
        self.assertEqual(role.LimitConnTime, False)
        self.assertEqual(role.MinutesLimit, "")
        self.assertEqual(role.LimitDailyConns, False)
        self.assertEqual(role.MaxDailyConns, "")
        self.assertEqual(role.AccessiblePlugins, [])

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
        self.assertEqual(role.Id, "1")
        self.assertEqual(role.Name, "Guest")
        self.assertEqual(role.DateCreated, "123")
        self.assertEqual(role.Enabled, True)
        self.assertEqual(role.SuperAdmin, True)
        self.assertEqual(role.ViewProps, True)
        self.assertEqual(role.EditProps, True)
        self.assertEqual(role.ViewFeeds, True)
        self.assertEqual(role.SubscribeFeeds, True)
        self.assertEqual(role.ViewMessages, True)
        self.assertEqual(role.PostMessages, True)
        self.assertEqual(role.UserLookup, True)
        self.assertEqual(role.AllPlugins, True)
        self.assertEqual(role.ConnectRemotely, True)
        self.assertEqual(role.LimitConnTime, True)
        self.assertEqual(role.MinutesLimit, "10")
        self.assertEqual(role.LimitDailyConns, True)
        self.assertEqual(role.MaxDailyConns, "1")
        self.assertEqual(role.AccessiblePlugins, ["1", "2", "3"])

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
        self.assertEqual(role.Id, "")
        self.assertEqual(role.Name, "")
        self.assertEqual(role.DateCreated, "")
        self.assertEqual(role.Enabled, False)
        self.assertEqual(role.SuperAdmin, False)
        self.assertEqual(role.ViewProps, False)
        self.assertEqual(role.EditProps, False)
        self.assertEqual(role.ViewFeeds, False)
        self.assertEqual(role.SubscribeFeeds, False)
        self.assertEqual(role.ViewMessages, False)
        self.assertEqual(role.PostMessages, False)
        self.assertEqual(role.UserLookup, False)
        self.assertEqual(role.AllPlugins, False)
        self.assertEqual(role.ConnectRemotely, False)
        self.assertEqual(role.LimitConnTime, False)
        self.assertEqual(role.MinutesLimit, "")
        self.assertEqual(role.LimitDailyConns, False)
        self.assertEqual(role.MaxDailyConns, "")
        self.assertEqual(role.AccessiblePlugins, [])

    if __name__ == "__main__":
        unittest.main()
