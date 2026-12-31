# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import sqlite3
import time

from tests.live.harness import LiveClient
from tests.live.ui_worker import NOTIFICATION_DELIVERY_TIMEOUT


def saved_notification(cluster, subject, message, sender_id, recipient_ids):
    with sqlite3.connect(cluster.directory / "subspace_db.sqlite") as connection:
        rows = connection.execute(
            "SELECT id, message, from_ FROM Notification WHERE subject = ?", (subject,)).fetchall()
        assert len(rows) == 1
        notification_id, saved_message, saved_sender = rows[0]
        assert saved_message == message
        assert str(saved_sender) == sender_id
        recipients = connection.execute(
            "SELECT toUserPropertyId FROM NotificationTo WHERE notificationId = ?",
            (notification_id,)).fetchall()
        assert sorted(str(row[0]) for row in recipients) == sorted(recipient_ids)
        return str(notification_id)


def recipient_state(cluster, notification_id, expected):
    deadline = time.monotonic() + 5
    while True:
        with sqlite3.connect(cluster.directory / "subspace_db.sqlite") as connection:
            actual = dict(connection.execute(
                "SELECT CAST(toUserPropertyId AS TEXT), unread FROM NotificationTo WHERE notificationId = ?",
                (notification_id,)).fetchall())
        if actual == expected:
            return
        if time.monotonic() >= deadline:
            raise AssertionError(f"Expected recipient read states {expected}, got {actual}")
        time.sleep(0.05)


def parameters(notification_id, subject, message, sender_id):
    return {"notification_id": notification_id, "subject": subject,
            "message": message, "sender_id": sender_id}


def wait_for_notification(client, **parameters):
    return client.command("notification_received", response_timeout=NOTIFICATION_DELIVERY_TIMEOUT + 5,
                          **parameters)


def test_online_user_notifications_send_receive_reply_and_recipient_isolation(live_cluster):
    sender, receiver, unrelated = live_cluster.clients
    users = live_cluster.users
    for client in live_cluster.clients:
        client.command("notification_prepare")
    assert receiver.command("notification_toolbar") == {
        "tooltips": ["New Notification", "Delete notification", "Mark unread"],
        "button_sizes": [(26, 26)] * 4,
        "icons": [True] * 4,
        "icon_sizes": [(18, 18)] * 4,
        "refresh_icon_size": (18, 18),
        "refresh_icon": True,
        "content_read_only": True,
        "delete_hidden_without_selection": True,
        "mark_unread_hidden_without_selection": True,
        "below_content": True,
        "aligned": True,
    }
    subject = 'Online "user-to-user" notification'
    message = "Hello from another user.\nQuotes: \"hello\"; backslash: \\; Unicode: \u00e9"
    sender.command("notification_send", subject=subject, message=message,
                   recipients={users[1]["user_id"]: "ONLINE"})
    notification_id = saved_notification(
        live_cluster, subject, message, users[0]["user_id"], [users[1]["user_id"]])
    args = parameters(notification_id, subject, message, users[0]["user_id"])
    assert wait_for_notification(receiver, require_event=True, unread=True, **args)["unread"]
    recipient_state(live_cluster, notification_id, {users[1]["user_id"]: 1})
    sender.command("notification_absent", subject=subject)
    unrelated.command("notification_absent", subject=subject)
    receiver.command("notification_read", **args)
    recipient_state(live_cluster, notification_id, {users[1]["user_id"]: 0})
    receiver.command("notification_mark_unread", **args)
    recipient_state(live_cluster, notification_id, {users[1]["user_id"]: 1})
    # Refresh opens the main dashboard and displays this notification, marking it read.
    receiver.command("notification_refresh", unread=False, **args)
    recipient_state(live_cluster, notification_id, {users[1]["user_id"]: 0})
    receiver.command("notification_delete", **args)
    recipient_state(live_cluster, notification_id, {})

    sender.command("notification_prepare")
    reply_subject = "Reply from the recipient"
    reply_body = "I received your notification."
    receiver.command("notification_send", surface="client", subject=reply_subject, message=reply_body,
                     recipients={users[0]["user_id"]: "ONLINE"})
    reply_id = saved_notification(
        live_cluster, reply_subject, reply_body, users[1]["user_id"], [users[0]["user_id"]])
    wait_for_notification(sender, require_event=True, unread=True,
                          **parameters(reply_id, reply_subject, reply_body, users[1]["user_id"]))
    unrelated.command("notification_absent", subject=reply_subject)


def test_shared_notification_to_online_and_offline_users_persists_and_is_independent(live_cluster):
    sender, online, offline = live_cluster.clients
    users = live_cluster.users
    offline.close()
    sender.command("status", expected={
        "connectedUsers": 2, "loggedInUsers": 2, "notLoggedInUsers": 0})
    online.command("notification_prepare")
    subject = "Online and offline recipients"
    message = "The same notification reaches both recipients, even after offline login."
    sender.command("notification_send", surface="client", subject=subject, message=message,
                   recipients={users[1]["user_id"]: "ONLINE", users[2]["user_id"]: "OFFLINE"})
    notification_id = saved_notification(
        live_cluster, subject, message, users[0]["user_id"],
        [users[1]["user_id"], users[2]["user_id"]])
    args = parameters(notification_id, subject, message, users[0]["user_id"])
    wait_for_notification(online, require_event=True, unread=True, **args)
    recipient_state(live_cluster, notification_id, {users[1]["user_id"]: 1, users[2]["user_id"]: 1})
    online.command("notification_read", **args)
    recipient_state(live_cluster, notification_id, {users[1]["user_id"]: 0, users[2]["user_id"]: 1})
    online.command("notification_delete", **args)
    recipient_state(live_cluster, notification_id, {users[2]["user_id"]: 1})
    saved_notification(live_cluster, subject, message, users[0]["user_id"], [users[2]["user_id"]])
    sender.command("notification_absent", subject=subject)

    user = users[2]
    reconnected = LiveClient({
        **user, "host": "127.0.0.1", "port": live_cluster.server.port,
        "use_encryption": live_cluster.server.encrypted,
        "system_status_refresh_interval_seconds": 1, "color_scheme": "light",
    }, live_cluster.directory / "offline-user-notification-client")
    try:
        assert reconnected.ready()["user_id"] == user["user_id"]
        # Login/startup fetch and the normal event watcher deliver the saved notification,
        # without the test forcing a refresh.
        wait_for_notification(reconnected, **args)
        reconnected.command("notification_read", **args)
        recipient_state(live_cluster, notification_id, {user["user_id"]: 0})
        reconnected.command("notification_refresh", unread=False, **args)
        online.command("notification_absent", subject=subject)
        reconnected.command("notification_delete", **args)
        recipient_state(live_cluster, notification_id, {})
        with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
            assert connection.execute(
                "SELECT COUNT(*) FROM Notification WHERE id = ?", (notification_id,)).fetchone()[0] == 0
        reconnected.command("screenshot")
    finally:
        reconnected.close()
