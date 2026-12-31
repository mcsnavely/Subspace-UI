# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import sqlite3

import pytest

from tests.live.harness import LiveClient


@pytest.fixture
def live_database_seed():
    def seed(database, users):
        with sqlite3.connect(database) as connection:
            connection.executemany("INSERT INTO Topic (id, name) VALUES (?, ?)",
                                   [(42, "General"), (43, "Other")])
            connection.executemany("INSERT INTO Thread (id, name, topicId) VALUES (?, ?, ?)",
                                   [(7, "A thread", 42), (8, "B thread", 42), (9, "Other thread", 43)])
            connection.executemany(
                "INSERT INTO Message (id, title, body, authorUserId, isPrivate, threadId) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                [(101, "First", "First body", users[0]["user_id"], 0, 7),
                 (102, "Second", "Second body", users[0]["user_id"], 0, 7),
                 (103, "Third", "Third body", users[0]["user_id"], 1, 8),
                 (104, "Other", "Other body", users[0]["user_id"], 0, 9)])
            connection.execute(
                "INSERT INTO MessageRecipient (userId, uuid, isRead, messageId) VALUES (?, ?, 0, 103)",
                (users[1]["user_id"], "recipient",))
    return seed


def read_ids(cluster, user_id):
    with sqlite3.connect(cluster.directory / "subspace_db.sqlite") as connection:
        return [row[0] for row in connection.execute(
            "SELECT messageId FROM MessageRead WHERE userId = ? ORDER BY messageId", (user_id,))]


def test_new_topic_appears_immediately_in_creator_list(live_cluster):
    topics = live_cluster.clients[0].command("board_create_topic", name="New live topic")
    assert "New live topic" in topics


def test_bold_message_thread_topic_reads_are_per_user_and_survive_reconnect(live_cluster):
    first, second, third = live_cluster.clients
    for client in (first, second, third):
        assert client.command("board_snapshot", topic_id="42",
                              expected={"topics": ["42", "43"], "threads": ["A thread", "B thread"],
                                        "messages": [101, 102]})
    assert all(read_ids(live_cluster, user["user_id"]) == [] for user in live_cluster.users)
    first.command("board_open", topic_id="42", expected={
        "topics": ["42", "43"], "threads": ["A thread", "B thread"], "messages": [102]})
    assert read_ids(live_cluster, live_cluster.users[0]["user_id"]) == [101]
    second.command("board_snapshot", topic_id="42", expected={
        "topics": ["42", "43"], "threads": ["A thread", "B thread"], "messages": [101, 102]})
    first.command("board_select", message_id=102, expected={
        "topics": ["42", "43"], "threads": ["B thread"], "messages": []})
    first.command("board_select", message_id=103, thread="B thread", expected={
        "topics": ["43"], "threads": [], "messages": []})
    assert read_ids(live_cluster, live_cluster.users[0]["user_id"]) == [101, 102, 103]
    assert read_ids(live_cluster, live_cluster.users[1]["user_id"]) == []
    assert read_ids(live_cluster, live_cluster.users[2]["user_id"]) == []
    first.close()
    user = live_cluster.users[0]
    reconnected = LiveClient({
        **user, "host": "127.0.0.1", "port": live_cluster.server.port,
        "use_encryption": live_cluster.server.encrypted,
        "system_status_refresh_interval_seconds": 1, "color_scheme": "light",
    }, live_cluster.directory / "read-reconnected-client")
    try:
        assert reconnected.ready()["user_id"] == user["user_id"]
        reconnected.command("board_snapshot", topic_id="42", expected={
            "topics": ["43"], "threads": [], "messages": []})
        assert read_ids(live_cluster, user["user_id"]) == [101, 102, 103]
        reconnected.command("screenshot")
    finally:
        reconnected.close()
