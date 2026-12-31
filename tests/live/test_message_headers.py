# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import sqlite3

import pytest


@pytest.fixture
def live_database_seed():
    def seed(database, users):
        with sqlite3.connect(database) as connection:
            connection.executemany("INSERT INTO Topic (id, name) VALUES (?, ?)",
                                   [(42, "General"), (43, "Other")])
            connection.executemany("INSERT INTO Thread (id, name, topicId) VALUES (?, ?, 42)",
                                   [(7, "Headers"), (8, "Public")])
            connection.executemany(
                "INSERT INTO Message (id, title, body, authorUserId, isPrivate, threadId) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                [(101, "To one", "Body", users[0]["user_id"], 0, 7),
                 (102, "To two", "Body", users[1]["user_id"], 1, 7),
                 (103, "To everyone", "Body", users[2]["user_id"], 0, 8)])
            connection.executemany(
                "INSERT INTO MessageRecipient (userId, uuid, isRead, messageId) VALUES (?, ?, 0, ?)",
                [(users[1]["user_id"], "second", 101),
                 (users[0]["user_id"], "first", 102), (users[2]["user_id"], "third", 102)])
    return seed


def test_selected_message_shows_to_line_under_from_line(live_cluster):
    first, second, _ = live_cluster.clients
    names = ["Live.{}".format(number) for number in range(1, 4)]
    both_threads = ["Headers", "Public"]
    first.command("board_snapshot", topic_id="42", expected={
        "topics": ["42"], "threads": both_threads, "messages": [101, 102]})
    first.command("board_open", topic_id="42", expected={
        "topics": ["42"], "threads": both_threads, "messages": [102]})
    first.command("board_select", message_id=101, header={"from": names[0], "to": names[1]},
                  expected={"topics": ["42"], "threads": both_threads, "messages": [102]})
    first.command("board_select", message_id=102,
                  header={"from": names[1], "to": ", ".join([names[0], names[2]])},
                  expected={"topics": ["42"], "threads": ["Public"], "messages": []})
    first.command("board_select", message_id=103, thread="Public",
                  header={"from": names[2], "to": "Everyone"},
                  expected={"topics": [], "threads": [], "messages": []})
    second.command("board_snapshot", topic_id="42", expected={
        "topics": ["42"], "threads": both_threads, "messages": [101, 102]})
    second.command("board_open", topic_id="42", expected={
        "topics": ["42"], "threads": both_threads, "messages": [102]})
    second.command("board_select", message_id=101, header={"from": names[0], "to": names[1]},
                   expected={"topics": ["42"], "threads": both_threads, "messages": [102]})
    first.command("screenshot")
