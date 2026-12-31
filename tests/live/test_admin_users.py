# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
from contextlib import closing
import json
import secrets
import sqlite3

import pytest

from controller.data_transfer_objects.user_model import UserBuilder


@pytest.fixture
def legacy_property_groups():
    return False


@pytest.fixture
def live_database_seed(legacy_property_groups):
    def seed(database, users):
        if legacy_property_groups:
            with closing(sqlite3.connect(database)) as connection, connection:
                connection.execute("UPDATE PropertyGroup SET id=id+80")
    return seed


@pytest.mark.parametrize("legacy_property_groups", [False, True], ids=["seed-groups", "legacy-groups"])
def test_admin_creates_and_edits_user_using_server_group(live_cluster, legacy_property_groups):
    admin = live_cluster.clients[0]
    password = secrets.token_urlsafe(24)
    first_name, last_name = 'New "User"', "Group\\Test"
    created = admin.command("admin_user_save", first_name=first_name, last_name=last_name,
                            password=password)
    database = live_cluster.directory / "subspace_db.sqlite"
    with closing(sqlite3.connect(database)) as connection:
        group_id, = connection.execute(
            "SELECT id FROM PropertyGroup WHERE name = 'users'").fetchone()
        if legacy_property_groups:
            assert group_id != 4
            assert connection.execute("SELECT id FROM PropertyGroup WHERE id = 4").fetchone() is None
        stored_group, name, value = connection.execute(
            "SELECT groupId, name, value FROM Property WHERE id = ?", (created["id"],)).fetchone()
        normal_role_id, = connection.execute(
            "SELECT id FROM Property WHERE name = 'NormalUsersRole'").fetchone()
    original = json.loads(base64.b64decode(value))
    assert stored_group == group_id
    assert name == first_name + "." + last_name
    assert original["firstName"] == first_name
    assert original["lastName"] == last_name
    assert original["passwordHash"] == UserBuilder.hash_password(password)
    assert created["roles"] == original["assignedRoleIds"] == [str(normal_role_id)]

    updated = admin.command("admin_user_save", user_id=created["id"],
                            first_name="Updated", last_name=last_name)
    assert updated == created
    with closing(sqlite3.connect(database)) as connection:
        stored_group, name, value = connection.execute(
            "SELECT groupId, name, value FROM Property WHERE id = ?", (created["id"],)).fetchone()
        assert connection.execute("SELECT COUNT(*) FROM Property WHERE groupId = ?",
                                  (group_id,)).fetchone()[0] == 4
    changed = json.loads(base64.b64decode(value))
    assert stored_group == group_id
    assert name == "Updated." + last_name
    assert changed == {**original, "id": created["id"], "firstName": "Updated"}

    assert admin.command("admin_user_delete", user_id=created["id"]) == 3
    listed = live_cluster.clients[1].command("user_list")["users"]
    assert {row["id"] for row in listed.values()} == {user["user_id"] for user in live_cluster.users}
    with closing(sqlite3.connect(database)) as connection:
        assert connection.execute("SELECT id FROM Property WHERE id=?", (created["id"],)).fetchone() is None
