# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import sqlite3

import pytest

from tests.live.harness import LiveClient


@pytest.fixture
def live_message_poll_interval():
    return 1


@pytest.fixture
def live_database_seed():
    def seed(database, users):
        with sqlite3.connect(database) as connection:
            connection.execute("INSERT INTO Topic (id, name) VALUES (42, 'Polling')")
            connection.execute("INSERT INTO Thread (id, name, topicId) VALUES (7, 'Discussion', 42)")
            connection.executemany(
                "INSERT INTO Message (id, title, body, authorUserId, isPrivate, threadId) VALUES (?, ?, ?, ?, ?, 7)",
                [(101, "Addressed public", "Body", users[0]["user_id"], 0),
                 (102, "Addressed private", "Body", users[0]["user_id"], 1),
                 (103, "Unaddressed public", "Body", users[0]["user_id"], 0),
                 (104, "Already read", "Body", users[0]["user_id"], 0)])
            connection.executemany(
                "INSERT INTO MessageRecipient (userId, uuid, isRead, messageId) VALUES (?, ?, 0, ?)",
                [(users[1]["user_id"], "second", 101), (users[1]["user_id"], "second", 102),
                 (users[2]["user_id"], "third", 102), (users[1]["user_id"], "second", 104)])
            connection.execute("INSERT INTO MessageRead (userId, messageId) VALUES (?, 104)",
                               (users[1]["user_id"],))
    return seed


def assert_polling_saved_no_notifications(cluster, posted_titles=()):
    # Posting saves one "New Message" notification per message; polling must never save any.
    with sqlite3.connect(cluster.directory / "subspace_db.sqlite") as connection:
        saved = connection.execute("SELECT subject, message FROM Notification ORDER BY id").fetchall()
    assert [subject for subject, _ in saved] == ["New Message"] * len(posted_titles), saved
    for (_, message), title in zip(saved, posted_titles):
        assert title in message, saved


def test_configured_polling_alerts_only_addressed_users_and_only_on_count_increase(live_cluster):
    owner, second, third = live_cluster.clients
    assert owner.command("addressed_state", count=0, alerts=0, wait_polls=2,
                         poll_interval_seconds=1)["temporary"] is None
    assert "2 unread" in second.command("addressed_state", count=2, alerts=1, wait_polls=2)["temporary"]
    assert "1 unread" in third.command("addressed_state", count=1, alerts=1, wait_polls=2)["temporary"]
    assert_polling_saved_no_notifications(live_cluster)
    second.command("addressed_dismiss")
    assert second.command("addressed_state", count=2, alerts=1, wait_polls=2)["temporary"] is None
    new_message = owner.command("addressed_post", title="Another public message",
                                recipients=[live_cluster.users[1]["user_id"]])
    second.command("addressed_state", count=3, alerts=2)
    third.command("addressed_state", count=1, alerts=1, wait_polls=2)
    second.command("addressed_read", message_id=new_message, count=2, alerts=2, wait_polls=2)
    owner.command("addressed_post", title="Another private message", private=True,
                  recipients=[live_cluster.users[1]["user_id"], live_cluster.users[2]["user_id"]])
    second.command("addressed_state", count=3, alerts=3)
    third.command("addressed_state", count=2, alerts=2)
    owner.command("addressed_state", count=0, alerts=0, wait_polls=2)
    assert_polling_saved_no_notifications(
        live_cluster, ("Another public message", "Another private message"))


def test_offline_ui_stops_polling_and_only_alerts_after_reconnecting(live_cluster):
    owner, second, third = live_cluster.clients
    third.command("addressed_state", count=1, alerts=1)
    third.command("addressed_disconnect", wait_ms=2200)
    third.close()
    owner.command("addressed_post", title="Public while offline",
                  recipients=[live_cluster.users[2]["user_id"]])
    second.command("addressed_state", count=2, alerts=1, wait_polls=2)
    assert_polling_saved_no_notifications(live_cluster, ("Public while offline",))
    user = live_cluster.users[2]
    reconnected = LiveClient({
        **user, "host": "127.0.0.1", "port": live_cluster.server.port,
        "use_encryption": live_cluster.server.encrypted,
        "system_status_refresh_interval_seconds": 1, "message_poll_interval_seconds": 2,
        "color_scheme": "light",
    }, live_cluster.directory / "poll-reconnected-client")
    try:
        assert reconnected.ready()["user_id"] == user["user_id"]
        result = reconnected.command("addressed_state", count=2, alerts=1, wait_polls=3,
                                     poll_interval_seconds=2)
        assert "2 unread" in result["temporary"]
        assert_polling_saved_no_notifications(live_cluster, ("Public while offline",))
    finally:
        reconnected.close()
