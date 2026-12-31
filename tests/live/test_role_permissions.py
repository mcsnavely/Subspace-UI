# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json
import sqlite3

import pytest


@pytest.fixture
def live_database_seed():
    def remove_new_permissions(database, _users):
        with sqlite3.connect(database) as connection:
            roles_group_id, = connection.execute(
                "SELECT id FROM PropertyGroup WHERE name='roles'").fetchone()
            for role_id, encoded_role in connection.execute(
                    "SELECT id, value FROM Property WHERE groupId = ? AND name = 'SuperAdminRole'",
                    (roles_group_id,)).fetchall():
                role = json.loads(base64.b64decode(encoded_role))
                assert all(role.get(permission) is False
                           for permission in ("viewUsers", "chatRooms", "sixDegrees"))
                for permission in ("viewUsers", "chatRooms", "sixDegrees"):
                    role.pop(permission, None)
                connection.execute(
                    "UPDATE Property SET value = ? WHERE id = ?",
                    (base64.b64encode(json.dumps(role).encode("utf-8")).decode("ascii"), role_id))

    return remove_new_permissions


def test_role_permissions_are_saved_and_existing_roles_migrate(live_cluster):
    name = "Live role permission test"
    result = live_cluster.clients[0].command("role_permissions_create", name=name)
    assert result["permissions"] == {"viewUsers": True, "chatRooms": True, "sixDegrees": True, "postToFeed": True}
    assert result["groups"] == ["Administration", "Chat Rooms", "Feeds", "Files",
                                "Messages", "Properties", "Users"]
    assert result["seeded_permissions"] == {
        "NormalUsersRole": {
            "viewUsers": True, "chatRooms": True, "sixDegrees": True,
            "limitConnTime": False, "limitDailyConns": False,
            "minutesLimit": "100", "maxDailyConns": "",
        },
        "TrialUsersRole": {
            "viewUsers": False, "chatRooms": False, "sixDegrees": False,
            "limitConnTime": True, "limitDailyConns": True,
            "minutesLimit": "25", "maxDailyConns": "2",
        },
    }
    for action in ("GET_ALL_USERS", "GET_ALL_USERS_WITH_STATUS"):
        assert ["AdminComponent", action, "ViewUsers"] in result["mappings"]
    assert ["ChatComponent", "START_ROOM", "ChatRooms"] in result["mappings"]
    assert ["SixDegreesComponent", "FIND_USER", "SixDegrees"] in result["mappings"]
    assert ["NotificationComponent", "GET_NOTIFICATIONS_FOR_USER", "ConnectRemotely"] in result["mappings"]

    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        roles_group_id, = connection.execute(
            "SELECT id FROM PropertyGroup WHERE name='roles'").fetchone()
        roles = [
            json.loads(base64.b64decode(value))
            for (value,) in connection.execute(
                "SELECT value FROM Property WHERE groupId = ?", (roles_group_id,))
        ]

    saved_role = next(role for role in roles if role["name"] == name)
    assert all(saved_role[field] is True for field in ("viewUsers", "chatRooms", "sixDegrees", "postToFeed"))
    migrated_roles = [role for role in roles if role.get("superAdmin")]
    assert migrated_roles
    for role in migrated_roles:
        assert all(role[field] is False for field in ("viewUsers", "chatRooms", "sixDegrees"))
    normal_role = next(role for role in roles if role["name"] == "NormalUsersRole")
    assert all(normal_role[field] is True for field in ("viewUsers", "chatRooms", "sixDegrees"))
