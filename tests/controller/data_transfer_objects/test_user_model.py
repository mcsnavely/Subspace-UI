# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import hashlib
import unittest

from controller.data_transfer_objects.user_model import UserBuilder


class TestUserModel(unittest.TestCase):

    def test_instantiate_builder(self):
        builder = UserBuilder()
        self.assertIsNotNone(builder)

    def test_instantiate_build_with_defaults(self):
        user = UserBuilder().build()
        self.assertIsNotNone(user)
        self.assertEqual(user.firstLogIn, "")
        self.assertEqual(user.firstName, "")
        self.assertEqual(user.lastLogIn, "")
        self.assertEqual(user.id, "")
        self.assertEqual(user.lastName, "")
        self.assertEqual(user.passwordHash, "")
        self.assertEqual(user.assignedRoleIds, [])
        self.assertEqual(user.blackListed, False)
        self.assertEqual(user.banned, False)
        self.assertEqual(user.excludeFromLookup, False)
        self.assertEqual(user.ipAddress, "")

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
        self.assertEqual(user.id, "1")
        self.assertEqual(user.firstName, "Joe")
        self.assertEqual(user.lastName, "Schmoe")
        self.assertEqual(user.firstLogIn, "123")
        self.assertEqual(user.lastLogIn, "456")
        self.assertEqual(user.passwordHash, "abc")
        self.assertEqual(user.assignedRoleIds, ["1", "2", "3"])
        self.assertEqual(user.blackListed, True)
        self.assertEqual(user.banned, True)
        self.assertEqual(user.excludeFromLookup, True)
        self.assertEqual(user.ipAddress, "192.0.0.1:700")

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
        self.assertEqual(user.id, "")
        self.assertEqual(user.firstName, "")
        self.assertEqual(user.lastName, "")
        self.assertEqual(user.firstLogIn, "")
        self.assertEqual(user.lastLogIn, "")
        self.assertEqual(user.passwordHash, "")
        self.assertEqual(user.assignedRoleIds, [])
        self.assertEqual(user.blackListed, False)
        self.assertEqual(user.banned, False)
        self.assertEqual(user.excludeFromLookup, False)
        self.assertEqual(user.ipAddress, "")

    def test_hash_password_matches_server_base64_hex_format(self):
        for password in ("plain text password", 'quotes" and slash\\', "caf\u00e9"):
            with self.subTest(password=password):
                stored_hash = UserBuilder.hash_password(password)
                server_hash = hashlib.sha256(password.encode("utf-8")).hexdigest()
                self.assertEqual(base64.b64decode(stored_hash).decode("ascii"), server_hash)
                self.assertEqual(len(stored_hash), 88)

    def test_hash_password_known_server_digest(self):
        stored_hash = UserBuilder.hash_password("abc")
        self.assertEqual(
            base64.b64decode(stored_hash).decode("ascii"),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")


if __name__ == "__main__":
    unittest.main()
