# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import sqlite3

from tests.live.harness import LiveClient


def invitation_parameters(cluster, room_id, room_name):
    return {
        "room_id": room_id, "room_name": room_name,
        "owner_id": cluster.users[0]["user_id"], "owner_name": cluster.users[0]["user_name"],
    }


def membership(cluster, room_id, user_id):
    with sqlite3.connect(cluster.directory / "subspace_db.sqlite") as connection:
        return connection.execute(
            "SELECT status, inviteNotified FROM Chat_Room_Member WHERE roomId = ? AND userId = ?",
            (room_id, user_id)).fetchone()


def assert_notification_removed(cluster, notification_id, user_id):
    with sqlite3.connect(cluster.directory / "subspace_db.sqlite") as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM NotificationTo WHERE notificationId = ? AND toUserPropertyId = ?",
            (notification_id, user_id)).fetchone()[0] == 0


def test_online_invitation_join_and_ignore_through_notifications(live_cluster):
    owner, joining, ignoring = live_cluster.clients
    users = live_cluster.users
    room_name = "Online invitation actions"
    room_id = owner.command("create_room", name=room_name)
    owner.command("invite", user_ids=[user["user_id"] for user in users[1:]])
    parameters = invitation_parameters(live_cluster, room_id, room_name)
    invitations = [client.command("invitation", require_event=True, **parameters)
                   for client in (joining, ignoring)]
    assert invitations[0]["id"] != invitations[1]["id"]
    for user in users[1:]:
        assert membership(live_cluster, room_id, user["user_id"]) == ("INVITED", 1)

    joined_notification = joining.command("join_invitation", **parameters)
    assert joined_notification == invitations[0]["id"]
    assert membership(live_cluster, room_id, users[1]["user_id"]) == ("JOINED", 1)
    assert_notification_removed(live_cluster, joined_notification, users[1]["user_id"])
    # Handling one recipient's invitation must not remove another recipient's invitation.
    assert ignoring.command("invitation", **parameters)["id"] == invitations[1]["id"]

    ignored_notification = ignoring.command("ignore_invitation", **parameters)
    assert ignored_notification == invitations[1]["id"]
    assert membership(live_cluster, room_id, users[2]["user_id"]) == ("IGNORED", 1)
    assert_notification_removed(live_cluster, ignored_notification, users[2]["user_id"])

    message = "Joined through my notification"
    joining.command("send", message=message)
    expected = [{"fromUserId": users[1]["user_id"], "message": message}]
    assert owner.command("messages", room_id=room_id, expected=expected) == expected
    assert joining.command("messages", room_id=room_id, expected=expected) == expected
    assert ignoring.command("no_polling") is True
    assert ignoring.command("cached_messages", room_id=room_id, expected=[]) == []


def test_offline_invitation_delivered_on_login_and_joined_from_notification(live_cluster):
    owner = live_cluster.clients[0]
    offline = live_cluster.clients[-1]
    user = live_cluster.users[-1]
    offline.close()
    owner.command("status", expected={
        "connectedUsers": 2, "loggedInUsers": 2, "notLoggedInUsers": 0})
    room_name = "Offline invitation delivery"
    room_id = owner.command("create_room", name=room_name)
    owner.command("invite", user_ids=[user["user_id"]])
    assert membership(live_cluster, room_id, user["user_id"]) == ("INVITED", 0)
    owner.command("send", message="Room history before the invitee logs in")

    config = {
        **user, "host": "127.0.0.1", "port": live_cluster.server.port,
        "use_encryption": live_cluster.server.encrypted,
        "system_status_refresh_interval_seconds": 1, "color_scheme": "light",
    }
    reconnected = LiveClient(config, live_cluster.directory / "offline-invite-client")
    try:
        assert reconnected.ready()["user_id"] == user["user_id"]
        parameters = invitation_parameters(live_cluster, room_id, room_name)
        invitation = reconnected.command("invitation", **parameters)
        assert membership(live_cluster, room_id, user["user_id"]) == ("INVITED", 1)
        # Login delivers the invitation, not membership or room messages.
        assert reconnected.command("cached_messages", room_id=room_id, expected=[]) == []
        notification_id = reconnected.command("join_invitation", **parameters)
        assert notification_id == invitation["id"]
        assert membership(live_cluster, room_id, user["user_id"]) == ("JOINED", 1)
        assert_notification_removed(live_cluster, notification_id, user["user_id"])
        expected = [{"fromUserId": live_cluster.users[0]["user_id"],
                     "message": "Room history before the invitee logs in"}]
        assert reconnected.command("messages", room_id=room_id, expected=expected) == expected
        reconnected.command("send", message="Joined after offline invitation delivery")
        expected.append({"fromUserId": user["user_id"],
                         "message": "Joined after offline invitation delivery"})
        assert owner.command("messages", room_id=room_id, expected=expected) == expected
        assert reconnected.command("messages", room_id=room_id, expected=expected) == expected
        reconnected.command("screenshot")
    finally:
        reconnected.close()
