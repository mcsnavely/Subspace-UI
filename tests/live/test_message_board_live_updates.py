import sqlite3

import pytest

from tests.live.test_user_notifications import parameters, saved_notification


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
    recipient.command("notification_received", unread=True,
                      **parameters(notification_id, "New Message", text, users[0]["user_id"]))
    observer.command("notification_absent", subject="New Message")
    author.command("notification_absent", subject="New Message")
