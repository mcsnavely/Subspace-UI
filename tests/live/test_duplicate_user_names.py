# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import sqlite3
import base64
import json

import pytest


@pytest.fixture
def live_database_seed():
    def seed(database, users):
        with sqlite3.connect(database) as connection:
            group_id, value = connection.execute(
                "SELECT groupId, value FROM Property WHERE id = ?", (users[0]["user_id"],)).fetchone()
            user = json.loads(base64.b64decode(value))
            user.update(firstName="Existing", lastName="User")
            connection.execute("INSERT INTO Property (groupId, name, value) VALUES (?, ?, ?)",
                               (group_id, "Existing.User", base64.b64encode(json.dumps(user).encode()).decode()))
    return seed


def test_duplicate_registration_can_be_corrected_and_database_blocks_duplicates(live_cluster):
    result = live_cluster.clients[0].command("duplicate_registration")
    assert "already exists" in result["error"]
    assert result["corrected"]
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        user_id, group_id, name, value = connection.execute(
            "SELECT id, groupId, name, value FROM Property WHERE name = 'Live.1'").fetchone()
        with pytest.raises(sqlite3.IntegrityError, match="already exists"):
            connection.execute("INSERT INTO Property (groupId, name, value) VALUES (?, ?, ?)",
                               (group_id, name.lower(), value))
        second_id = connection.execute(
            "SELECT id FROM Property WHERE name = 'Live.2'").fetchone()[0]
        with pytest.raises(sqlite3.IntegrityError, match="already exists"):
            connection.execute("UPDATE Property SET name = ? WHERE id = ?", (name, second_id))
        connection.execute("UPDATE Property SET value = ? WHERE id = ?", (value, user_id))
