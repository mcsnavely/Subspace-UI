# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import os
import sqlite3
import time

import pytest

from utils.byte_size import format_byte_size


@pytest.fixture
def live_database_seed():
    def seed(database, users):
        with sqlite3.connect(database) as connection:
            connection.execute("INSERT INTO Topic (id, name) VALUES (42, 'General')")
            connection.execute("INSERT INTO Thread (id, name, topicId) VALUES (7, 'Status', 42)")
            connection.executemany(
                "INSERT INTO Message (id, title, body, authorUserId, isPrivate, threadId) "
                "VALUES (?, ?, ?, ?, 0, 7)",
                [(100 + number, f"Seeded {number}", "Body", user["user_id"])
                 for number, user in enumerate(users, 1)])
    return seed


def database_counts(database):
    with sqlite3.connect(database) as connection:
        return {
            "totalMessages": connection.execute("SELECT COUNT(*) FROM Message").fetchone()[0],
            "totalChatRooms": connection.execute("SELECT COUNT(*) FROM Chat_Room").fetchone()[0],
        }


def test_system_status_shows_server_database_statistics(live_cluster):
    database = live_cluster.directory / "subspace_db.sqlite"
    first, second, third = live_cluster.clients
    first.command("create_room", name="Status room one")
    second.command("create_room", name="Status room two")
    counts = database_counts(database)
    assert counts == {"totalMessages": 3, "totalChatRooms": 2}
    expected = {"totalUsers": len(live_cluster.users), **counts}

    for client in (first, second, third):
        deadline = time.monotonic() + 10
        while True:
            result = client.command("system_statistics", expected=expected)
            statistics, rendered = result["statistics"], result["rendered"]
            if statistics["databaseSizeBytes"] == os.path.getsize(database) or time.monotonic() > deadline:
                break
            time.sleep(0.2)
        assert os.path.realpath(statistics["databasePath"]) == os.path.realpath(database)
        assert statistics["databaseSizeBytes"] == os.path.getsize(database)
        assert rendered == {
            "totalUsers": str(expected["totalUsers"]),
            "totalMessages": str(expected["totalMessages"]),
            "totalChatRooms": str(expected["totalChatRooms"]),
            "databaseSize": format_byte_size(statistics["databaseSizeBytes"]),
            "databasePath": statistics["databasePath"],
            "databasePathToolTip": statistics["databasePath"],
        }
    first.command("screenshot")
