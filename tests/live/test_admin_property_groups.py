# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
from contextlib import closing
import json
import sqlite3

import pytest

SEEDED_GROUP_IDS = {"properties": 1, "plugins": 3, "roles": 5}
EXISTING_PLUGIN = 'Live "plugins" item'


@pytest.fixture
def legacy_property_groups():
    return False


@pytest.fixture
def live_database_seed(legacy_property_groups):
    def seed(database, users):
        with closing(sqlite3.connect(database)) as connection, connection:
            if legacy_property_groups:
                connection.execute("UPDATE PropertyGroup SET id=id+80")
            group_id, = connection.execute("SELECT id FROM PropertyGroup WHERE name='plugins'").fetchone()
            metadata = {"version": "1.0", "key": "live.existing", "description": "first value"}
            connection.execute("INSERT INTO Property (groupId, name, value) VALUES (?, ?, ?)",
                               (group_id, EXISTING_PLUGIN, base64.b64encode(json.dumps(metadata).encode()).decode()))
    return seed


def stored(database, group, name):
    with closing(sqlite3.connect(database)) as connection:
        group_id, = connection.execute("SELECT id FROM PropertyGroup WHERE name = ?", (group,)).fetchone()
        rows = connection.execute("SELECT id, groupId, value FROM Property WHERE name = ?", (name,)).fetchall()
        missing_default = connection.execute(
            "SELECT id FROM PropertyGroup WHERE id = ?", (SEEDED_GROUP_IDS[group],)).fetchone() is None
    return group_id, rows, missing_default


def decoded(group, value):
    if group == "properties":
        return value
    data = json.loads(base64.b64decode(value))
    return data["viewUsers"] if group == "roles" else data["description"]


@pytest.mark.parametrize("legacy_property_groups", [False, True], ids=["seed-groups", "legacy-groups"])
@pytest.mark.parametrize("group", ["properties", "roles"])
def test_admin_creates_edits_and_deletes_using_server_group(live_cluster, legacy_property_groups, group):
    admin = live_cluster.clients[0]
    database = live_cluster.directory / "subspace_db.sqlite"
    name = f'Live "{group}" item'
    created_value, edited_value = ("first value", "edited value") if group != "roles" else (False, True)

    group_id, rows, missing_default = stored(database, group, name)
    assert rows == []
    assert missing_default == legacy_property_groups
    with closing(sqlite3.connect(database)) as connection:
        loaded_rows = connection.execute("SELECT COUNT(*) FROM Property WHERE groupId = ?", (group_id,)).fetchone()[0]
    if group == "properties":
        assert loaded_rows == 0, "the seeded properties group should be empty so creation resolves the group by name"

    def command(operation, **extra):
        return admin.command("admin_property_group", group=group, operation=operation, name=name, **extra)

    created = command("create", value=str(created_value) if group != "roles" else None)
    _, rows, _ = stored(database, group, name)
    (property_id, stored_group, value), = rows
    assert str(property_id) == created["id"]
    assert stored_group == group_id
    assert decoded(group, value) == created_value

    edited = command("edit", value=edited_value if group != "roles" else None, original=name)
    _, rows, _ = stored(database, group, name)
    assert rows[0][:2] == (property_id, group_id) and len(rows) == 1
    assert edited == created
    assert decoded(group, rows[0][2]) == edited_value

    command("delete")
    assert stored(database, group, name)[1] == []


@pytest.mark.parametrize("legacy_property_groups", [False, True], ids=["seed-groups", "legacy-groups"])
def test_admin_edits_existing_plugin_metadata(live_cluster, legacy_property_groups):
    admin = live_cluster.clients[0]
    database = live_cluster.directory / "subspace_db.sqlite"
    group_id, rows, missing_default = stored(database, "plugins", EXISTING_PLUGIN)
    (property_id, stored_group_id, value), = rows
    assert missing_default == legacy_property_groups
    assert stored_group_id == group_id
    assert decoded("plugins", value) == "first value"

    edited = admin.command("admin_property_group", group="plugins", operation="edit",
                           name=EXISTING_PLUGIN, value="edited value")
    _, rows, _ = stored(database, "plugins", EXISTING_PLUGIN)
    assert edited["id"] == str(property_id)
    assert [(row_id, group, decoded("plugins", value)) for row_id, group, value in rows] == [
        (property_id, group_id, "edited value")]
