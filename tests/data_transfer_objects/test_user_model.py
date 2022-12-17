import unittest

from controller.data_transfer_objects.user_model import UserBuilder


# TODO: Add more unit tests!

class TestUserModel(unittest.TestCase):

    def test_instantiate_builder(self):
        builder = UserBuilder()
        self.assertIsNotNone(builder)

    def test_instantiate_build_with_defaults(self):
        user = UserBuilder().build()
        self.assertIsNotNone(user)
        self.assertEqual(user.FirstLogIn, "")
        self.assertEqual(user.FirstName, "")
        self.assertEqual(user.LastLogIn, "")
        self.assertEqual(user.Id, "")
        self.assertEqual(user.LastName, "")
        self.assertEqual(user.PasswordHash, "")
        self.assertEqual(user.AssignedRoleIds, [])
        self.assertEqual(user.BlackListed, False)
        self.assertEqual(user.Banned, False)
        self.assertEqual(user.ExcludeFromLookup, False)
        self.assertEqual(user.IpAddress, "")

    def test_instantiate_build_with_data(self):
        user = UserBuilder() \
            .with_id("1") \
            .with_first_name("Joe") \
            .with_last_name("Schmoe") \
            .with_first_log_in("123") \
            .with_last_log_in("456") \
            .with_password("abc") \
            .with_role_ids(["1", "2", "3"]) \
            .black_listed(True) \
            .banned(True) \
            .exclude_from_lookup(True) \
            .with_ip_address("192.0.0.1:700") \
            .build()

        self.assertIsNotNone(user)
        self.assertEqual(user.Id, "1")
        self.assertEqual(user.FirstName, "Joe")
        self.assertEqual(user.LastName, "Schmoe")
        self.assertEqual(user.FirstLogIn, "123")
        self.assertEqual(user.LastLogIn, "456")
        self.assertEqual(user.PasswordHash, "ungWv48Bz+pBQUDeXa4iI7ADYaOWF3qctBD/YfIAFa0=")
        self.assertEqual(user.AssignedRoleIds, ["1", "2", "3"])
        self.assertEqual(user.BlackListed, True)
        self.assertEqual(user.Banned, True)
        self.assertEqual(user.ExcludeFromLookup, True)
        self.assertEqual(user.IpAddress, "192.0.0.1:700")

    def test_instantiate_build_with_none(self):
        user = UserBuilder() \
            .with_id(None) \
            .with_first_name(None) \
            .with_last_name(None) \
            .with_first_log_in(None) \
            .with_last_log_in(None) \
            .with_password(None) \
            .with_role_ids(None) \
            .black_listed(None) \
            .banned(None) \
            .exclude_from_lookup(None) \
            .with_ip_address(None) \
            .build()

        self.assertIsNotNone(user)
        self.assertEqual(user.Id, "")
        self.assertEqual(user.FirstName, "")
        self.assertEqual(user.LastName, "")
        self.assertEqual(user.FirstLogIn, "")
        self.assertEqual(user.LastLogIn, "")
        self.assertEqual(user.PasswordHash, "")
        self.assertEqual(user.AssignedRoleIds, [])
        self.assertEqual(user.BlackListed, False)
        self.assertEqual(user.Banned, False)
        self.assertEqual(user.ExcludeFromLookup, False)
        self.assertEqual(user.IpAddress, "")


if __name__ == "__main__":
    unittest.main()
