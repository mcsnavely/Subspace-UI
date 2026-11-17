import base64
from contextlib import closing
import json
import sqlite3

import pytest

SEEDED_GROUP_IDS = {"properties": 1, "plugins": 3, "roles": 5}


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
@pytest.mark.parametrize("group", ["properties", "plugins", "roles"])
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
