# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import sqlite3

import pytest

from tests.live.test_user_notifications import parameters, saved_notification, wait_for_notification


@pytest.fixture
def live_database_seed():
    def seed(database, users):
        with sqlite3.connect(database) as connection:
            connection.execute("INSERT INTO Topic (id, name) VALUES (42, 'Live board')")
            connection.execute("INSERT INTO Thread (id, name, topicId) VALUES (7, 'Discussion', 42)")
            connection.execute(
                "INSERT INTO Message (id, title, body, authorUserId, isPrivate, threadId) "
                "VALUES (101, 'Existing', 'Body', ?, 0, 7)", (users[0]["user_id"],))
    return seed


def test_other_clients_see_new_topics_and_messages_and_recipients_are_notified(live_cluster):
    # The default 300 second addressed-message poll cannot explain any update seen here.
    author, recipient, observer = live_cluster.clients
    users = live_cluster.users
    for client in (recipient, observer):
        client.command("notification_prepare")
        client.command("board_live", open_topic="Live board", message="Existing")

    author.command("board_create_topic", name="Pushed topic")
    recipient.command("board_live", topic="Pushed topic")
    observer.command("board_live", topic="Pushed topic")

    author.command("addressed_post", title="Pushed message", recipients=[users[1]["user_id"]])
    recipient.command("board_live", message="Pushed message")
    observer.command("board_live", message="Pushed message")

    text = 'You were sent "Pushed message" in topic "Live board".'
    notification_id = saved_notification(live_cluster, "New Message", text, users[0]["user_id"],
                                         [users[1]["user_id"]])
    wait_for_notification(recipient, unread=True,
                          **parameters(notification_id, "New Message", text, users[0]["user_id"]))
    observer.command("notification_absent", subject="New Message")
    author.command("notification_absent", subject="New Message")


def test_message_board_dialogs_rename_post_reply_edit_and_delete(live_cluster):
    author, recipient, observer = live_cluster.clients
    author_id, recipient_id, _ = [user["user_id"] for user in live_cluster.users]
    topic = "Renamed live board"
    observer.command("board_live", open_topic="Live board")
    assert str(author.command("board_edit_topic", topic="Live board", name=topic)) == "42"
    assert "Live board" not in observer.command("board_live", topic=topic)

    original = author.command("board_submit_message", operation="new", topic=topic, title="Question",
                              body="Original question", recipients=[recipient_id])
    assert recipient.command("board_read_message", topic=topic, message_id=original,
                             body="Original question", post_count=1) == {"from": "Live.1", "to": "Live.2"}
    reply = recipient.command("board_submit_message", operation="reply", topic=topic, message_id=original,
                              prefill=["RE: Question", ">>Original question"], reply_to=author_id,
                              title="RE: Question", body="First answer")
    assert reply != original
    assert author.command("board_read_message", topic=topic, message_id=reply,
                          body="First answer", post_count=2) == {"from": "Live.2", "to": "Live.1"}
    assert recipient.command("board_submit_message", operation="edit", topic=topic, message_id=reply,
                             prefill=["RE: Question", "First answer"],
                             title="RE: Question", body="Corrected answer") == reply
    assert author.command("board_read_message", topic=topic, message_id=reply,
                          body="Corrected answer") == {"from": "Live.2", "to": "Live.1"}

    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        original_row, reply_row = connection.execute(
            "SELECT m.id, m.threadId, m.body FROM Message m JOIN Thread t ON t.id=m.threadId "
            "WHERE t.topicId=42 AND m.id IN (?, ?) ORDER BY m.id", (original, reply)).fetchall()
        assert original_row == (original, reply_row[1], "Original question")
        assert reply_row == (reply, original_row[1], "Corrected answer")

    author.command("board_create_topic", name="Empty disposable topic")
    assert observer.command("board_live", topic="Empty disposable topic")
    deleted = author.command("board_delete_topic", topic="Empty disposable topic")
    assert "Empty disposable topic" not in observer.command("board_live", absent_topic="Empty disposable topic")
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        assert connection.execute("SELECT id FROM Topic WHERE id=?", (deleted,)).fetchone() is None
