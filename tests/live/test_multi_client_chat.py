# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import sqlite3
import time
import json
import base64

import pytest

from tests.live.harness import LiveClient
from utils.color_scheme import load_color_scheme


@pytest.fixture
def live_database_seed(request):
    def seed(database, users):
        if not getattr(request, "param", True):
            return
        with sqlite3.connect(database) as connection:
            if request.node.name.startswith("test_kick_permissions"):
                connection.execute(
                    "DELETE FROM RoleFieldMapping WHERE component='ChatComponent' AND action='KICK_ROOM_MEMBER'")
            # Databases created before pushed chat lack these mappings; the server's startup migration restores them.
            connection.execute(
                "DELETE FROM RoleFieldMapping WHERE component='ChatComponent' AND action IN "
                "('GET_CHAT_CAPABILITIES','GET_MESSAGES_AFTER_ID','MARK_ROOM_READ')")
            groups = dict(connection.execute("SELECT name, id FROM PropertyGroup"))
            role_value, = connection.execute(
                "SELECT value FROM Property WHERE groupId = ?", (groups["roles"],)).fetchone()
            role = json.loads(base64.b64decode(role_value))
            role.update({key: True for key, value in role.items() if isinstance(value, bool)})
            role.update({"name": "live-chat-member", "superAdmin": False})
            if request.node.name.startswith("test_kick_permissions"):
                role["viewMessages"] = False
            member_role_id = connection.execute(
                "INSERT INTO Property (groupId, name, value) VALUES (?, ?, ?)",
                (groups["roles"], "live-chat-member",
                 base64.b64encode(json.dumps(role).encode("utf-8")).decode("ascii"))).lastrowid
            ordinary_users = users[:2] if request.node.name.startswith("test_kick_permissions") else users[:1]
            for ordinary_user in ordinary_users:
                user_id = ordinary_user["user_id"]
                user_value, = connection.execute(
                    "SELECT value FROM Property WHERE id = ?", (user_id,)).fetchone()
                user = json.loads(base64.b64decode(user_value))
                user["assignedRoleIds"] = [str(member_role_id)]
                connection.execute(
                    "UPDATE Property SET value = ? WHERE id = ?",
                    (base64.b64encode(json.dumps(user).encode("utf-8")).decode("ascii"), user_id))
    return seed


def wait_read_position(cluster, room_id, user_id, expected):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        with sqlite3.connect(cluster.directory / "subspace_db.sqlite") as connection:
            position = connection.execute(
                "SELECT lastReadMessageId FROM Chat_Room_Member WHERE roomId = ? AND userId = ?",
                (room_id, user_id)).fetchone()[0]
        if position == expected:
            return
        time.sleep(0.05)
    assert position == expected


def test_ordinary_member_read_position_advances_on_a_database_from_before_pushed_chat(live_cluster):
    member, owner = live_cluster.clients[:2]
    users = live_cluster.users
    room_id = owner.command("create_room", name="Ordinary member read position")
    owner.command("invite", user_ids=[users[0]["user_id"]])
    assert member.command("join_room", room_id=room_id) == room_id
    messages = []
    for number in range(3):
        text = f"For the ordinary member {number + 1}"
        owner.command("send", message=text)
        messages.append({"fromUserId": users[1]["user_id"], "message": text})
    assert member.command("messages", room_id=room_id, expected=messages) == messages
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        latest = connection.execute("SELECT MAX(id) FROM Chat_Message WHERE roomId = ?", (room_id,)).fetchone()[0]
    wait_read_position(live_cluster, room_id, users[0]["user_id"], latest)
    log = (live_cluster.directory / "server.log").read_text(encoding="utf-8")
    for action in ("GET_CHAT_CAPABILITIES", "GET_MESSAGES_AFTER_ID", "MARK_ROOM_READ"):
        assert f"Target action not authorized: {action}" not in log


def test_super_admin_can_read_then_join_rooms_without_an_invitation(live_cluster):
    clients = live_cluster.clients
    room_id = clients[0].command("create_room", name="Administrator-visible room")
    assert int(room_id) > 0
    clients[0].command("send", message="Visible to the super administrator")

    controls = clients[1].command("admin_open_room", room_id=room_id)

    assert controls == {"send_enabled": False, "input_enabled": False}
    expected = [{"fromUserId": live_cluster.users[0]["user_id"],
                 "message": "Visible to the super administrator"}]
    assert clients[1].command("messages", room_id=room_id, expected=expected) == expected

    assert clients[1].command("join_selected_room", room_id=room_id) == room_id
    clients[1].command("send", message="Joined without an invitation")
    expected.append({"fromUserId": live_cluster.users[1]["user_id"],
                     "message": "Joined without an invitation"})
    assert clients[0].command("messages", room_id=room_id, expected=expected) == expected


def test_super_admin_can_join_full_room_while_ordinary_users_stay_restricted(live_cluster):
    ordinary, owner, administrator = live_cluster.clients
    users = live_cluster.users
    assert administrator.command("join_room_rejected", room_id="999999") == "BAD_REQUEST"
    room_id = owner.command("create_room", name="Full chat room")
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        group_id, value = connection.execute(
            "SELECT groupId, value FROM Property WHERE id = ?", (users[0]["user_id"],)).fetchone()
        template = json.loads(base64.b64decode(value))
        for number in range(9):
            user = {**template, "firstName": "Capacity", "lastName": str(number + 1)}
            user_id = connection.execute(
                "INSERT INTO Property (groupId, name, value) VALUES (?, ?, ?)",
                (group_id, f"Capacity.{number + 1}",
                 base64.b64encode(json.dumps(user).encode()).decode())).lastrowid
            connection.execute(
                "INSERT INTO Chat_Room_Member "
                "(roomId, userId, status, inviteNotified, lastReadMessageId, lastReadEpochMs, lastUpdatedEpochMs) "
                "VALUES (?, ?, 'JOINED', 1, 0, 0, ?)",
                (room_id, user_id, int(time.time() * 1000)))
        assert connection.execute(
            "SELECT COUNT(*) FROM Chat_Room_Member WHERE roomId = ? AND status = 'JOINED'",
            (room_id,)).fetchone()[0] == 10

    assert ordinary.command("join_room_rejected", room_id=room_id) == "BAD_REQUEST"
    owner.command("invite", user_ids=[users[0]["user_id"]])
    assert ordinary.command("join_room_rejected", room_id=room_id) == "BAD_REQUEST"
    assert administrator.command("admin_open_room", room_id=room_id) == {
        "send_enabled": False, "input_enabled": False}
    assert administrator.command("join_selected_room", room_id=room_id) == room_id
    administrator.command("send", message="Administrator joined a full room")
    expected = [{"fromUserId": users[2]["user_id"], "message": "Administrator joined a full room"}]
    assert owner.command("messages", room_id=room_id, expected=expected) == expected
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM Chat_Room_Member WHERE roomId = ? AND status = 'JOINED'",
            (room_id,)).fetchone()[0] == 11
        assert connection.execute(
            "SELECT status FROM Chat_Room_Member WHERE roomId = ? AND userId = ?",
            (room_id, users[0]["user_id"])).fetchone()[0] == "INVITED"


def test_super_admin_can_delete_another_owners_room_without_joining(live_cluster):
    ordinary, owner, administrator = live_cluster.clients
    users = live_cluster.users
    retained_room = ordinary.command("create_room", name="Deletion isolation")
    ordinary.command("send", message="Keep this room's history")
    deleted_room = owner.command("create_room", name="Deletion isolation")
    owner.command("send", message="Delete this room's history")
    owner.command("invite", user_ids=[users[0]["user_id"]])
    ordinary.command("join_room", room_id=deleted_room)
    assert ordinary.command("room_delete_enabled", room_id=deleted_room) is False
    assert administrator.command("admin_open_room", room_id=deleted_room) == {
        "send_enabled": False, "input_enabled": False}
    assert administrator.command("room_delete_enabled", room_id=deleted_room) is True
    administrator.command("delete_selected_room", room_id=deleted_room, cancel=True)

    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM Chat_Room WHERE id = ?", (deleted_room,)).fetchone()[0] == 1
        assert connection.execute(
            "SELECT COUNT(*) FROM Chat_Room_Member WHERE roomId = ? AND userId = ?",
            (deleted_room, users[2]["user_id"])).fetchone()[0] == 0

    assert administrator.command("delete_selected_room", room_id=deleted_room) == deleted_room
    assert owner.command("room_deleted", room_id=deleted_room, active=True)
    assert ordinary.command("room_deleted", room_id=deleted_room, active=True)
    assert administrator.command("room_deleted", room_id=deleted_room)
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        for table, key in (("Chat_Room", "id"), ("Chat_Room_Member", "roomId"), ("Chat_Message", "roomId")):
            assert connection.execute(
                f"SELECT COUNT(*) FROM {table} WHERE {key} = ?", (deleted_room,)).fetchone()[0] == 0
        assert connection.execute(
            "SELECT COUNT(*) FROM Chat_Room WHERE id = ?", (retained_room,)).fetchone()[0] == 1
    ordinary.command("open_room", room_id=retained_room)
    expected = [{"fromUserId": users[0]["user_id"], "message": "Keep this room's history"}]
    assert ordinary.command("messages", room_id=retained_room, expected=expected) == expected


def test_member_selection_survives_automatic_refresh(live_cluster):
    member, owner = live_cluster.clients[:2]
    room_id = owner.command("create_room", name="Member selection")
    user_id = live_cluster.users[0]["user_id"]
    owner.command("invite", user_ids=[user_id])
    member.command("join_room", room_id=room_id)

    assert owner.command("member_selection_after_refresh", user_id=user_id) == {
        "selected_user_id": str(user_id), "kick_enabled": True}


def test_kick_permissions_and_superadmin_protection(live_cluster):
    owner, member, administrator = live_cluster.clients
    users = live_cluster.users
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        assert connection.execute(
            "SELECT fieldName FROM RoleFieldMapping WHERE component='ChatComponent' AND action='KICK_ROOM_MEMBER'"
        ).fetchall() == [("ChatRooms",)]
    room_id = owner.command("create_room", name="Kick permissions")
    owner.command("invite", user_ids=[users[1]["user_id"], users[2]["user_id"]])
    member.command("join_room", room_id=room_id)
    administrator.command("admin_open_room", room_id=room_id)

    assert owner.command("kick_permission", room_id=room_id, user_id=users[2]["user_id"]) is False
    assert member.command("kick_permission", room_id=room_id, user_id=users[0]["user_id"]) is False
    assert administrator.command("kick_permission", room_id=room_id, user_id=users[2]["user_id"]) is False
    assert administrator.command("kick_permission", room_id=room_id, user_id=users[1]["user_id"]) is True
    assert owner.command("kick_request_rejected", room_id=room_id, user_id=users[2]["user_id"]) == "NOT_AUTHORIZED"
    assert member.command("kick_request_rejected", room_id=room_id, user_id=users[0]["user_id"]) == "NOT_AUTHORIZED"

    owner.command("kick_user", room_id=room_id, user_id=users[1]["user_id"])
    assert member.command("room_kicked", room_id=room_id)
    owner.command("invite", user_ids=[users[1]["user_id"]])
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        invite_rows = connection.execute(
            "SELECT n.message FROM Notification n JOIN NotificationTo t ON t.notificationId = n.id "
            "WHERE n.subject = 'Chat Room Invitation' AND t.toUserPropertyId = ?",
            (users[1]["user_id"],)).fetchall()
    assert any(json.loads(row[0]).get("roomId") == int(room_id) for row in invite_rows)
    administrator.command("kick_user", room_id=room_id, user_id=users[1]["user_id"])
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        status = connection.execute(
            "SELECT status FROM Chat_Room_Member WHERE roomId = ? AND userId = ?",
            (room_id, users[1]["user_id"])).fetchone()[0]
        invite_rows = connection.execute(
            "SELECT n.message FROM Notification n JOIN NotificationTo t ON t.notificationId = n.id "
            "WHERE n.subject = 'Chat Room Invitation' AND t.toUserPropertyId = ?",
            (users[1]["user_id"],)).fetchall()
        admin_status = connection.execute(
            "SELECT status FROM Chat_Room_Member WHERE roomId = ? AND userId = ?",
            (room_id, users[2]["user_id"])).fetchone()[0]
    assert status == "IGNORED"
    assert admin_status == "INVITED"
    assert not any(json.loads(row[0]).get("roomId") == int(room_id) for row in invite_rows)


def test_chat_starts_at_first_message_without_leading_scroll_space(live_cluster):
    client = live_cluster.clients[0]
    user_id = live_cluster.users[0]["user_id"]
    room_id = client.command("create_room", name="Chat scroll boundaries")
    client.command("send", message="First")
    expected = [{"fromUserId": user_id, "message": "First"}]
    assert client.command("messages", room_id=room_id, expected=expected) == expected

    bounds = client.command("chat_scroll_bounds")
    assert bounds["minimum"] == bounds["maximum"] == bounds["value"] == 0
    assert bounds["first_top"] == 0
    assert bounds["first_height"] < bounds["viewport_height"]

    for number in range(10):
        text = f"More history {number + 1}"
        client.command("send", message=text)
        expected.append({"fromUserId": user_id, "message": text})
    assert client.command("messages", room_id=room_id, expected=expected) == expected
    bounds = client.command("chat_scroll_bounds", scroll_to_top=True)
    assert bounds["maximum"] > 0
    assert bounds["minimum"] == bounds["value"] == bounds["first_top"] == 0
    assert bounds["first_height"] < bounds["viewport_height"]


def test_incoming_message_holds_position_inside_an_extra_long_bubble(live_cluster):
    owner, reader = live_cluster.clients[:2]
    users = live_cluster.users
    room_id = owner.command("create_room", name="Long bubble scrolling")
    owner.command("invite", user_ids=[users[1]["user_id"]])
    reader.command("join_room", room_id=room_id)
    long_text = " ".join(f"word{number}" for number in range(1500))
    expected = []
    for text in ["Before 1", "Before 2", long_text, "After 1", "After 2"]:
        owner.command("send", message=text)
        expected.append({"fromUserId": users[0]["user_id"], "message": text})
    assert reader.command("messages", room_id=room_id, expected=expected) == expected
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        long_id, = connection.execute(
            "SELECT id FROM Chat_Message WHERE roomId = ? AND message = ?", (room_id, long_text)).fetchone()

    held = reader.command("scroll_into_chat_message", message_id=long_id)
    assert held["item_top"] < 0 < held["viewport_height"] < held["item_bottom"]
    assert held["value"] < held["maximum"]

    owner.command("send", message="Arrived while reading the long message")
    expected.append({"fromUserId": users[0]["user_id"], "message": "Arrived while reading the long message"})
    assert reader.command("messages", room_id=room_id, expected=expected) == expected
    after = reader.command("chat_scroll_position", message_id=long_id)
    assert (after["value"], after["item_top"], after["item_bottom"]) == \
        (held["value"], held["item_top"], held["item_bottom"])


def test_scrollback_bookmark_survives_restart_and_messages_have_sender_styles(live_cluster):
    owner, reader = live_cluster.clients[:2]
    users = live_cluster.users
    room_id = owner.command("create_room", name="Persistent scrollback")
    owner.command("invite", user_ids=[users[1]["user_id"]])
    reader.command("join_room", room_id=room_id)
    messages = []
    for number in range(60):
        sender = number % 2
        text = f"Note {number + 1}"
        live_cluster.clients[sender].command("send", message=text)
        messages.append({"fromUserId": users[sender]["user_id"], "message": text})
    assert reader.command("messages", room_id=room_id, expected=messages) == messages
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        message_ids = [row[0] for row in connection.execute(
            "SELECT id FROM Chat_Message WHERE roomId = ? ORDER BY id", (room_id,))]
    latest, bookmark = message_ids[-1], message_ids[24]
    wait_read_position(live_cluster, room_id, users[1]["user_id"], latest)

    scheme = load_color_scheme("light")
    scheme_colors = {color.name() for color in scheme.values()}
    for client, user in zip((owner, reader), users):
        styles = client.command("chat_message_styles", room_id=room_id)
        assigned = {}
        for style in styles:
            assert style["color"] in scheme_colors
            assert style["alignment"] == ("right" if style["sender"] == user["user_id"] else "left")
            if style["sender"] in assigned:
                assert assigned[style["sender"]] == style["color"]
            assigned[style["sender"]] = style["color"]
        assert len(set(assigned.values())) == 2
        for style in styles[-2:]:
            assert style["bubble"] != scheme["base"].name()
            assert style["opposite_side"] == scheme["base"].name()
        assert styles[-2]["bubble"] != styles[-1]["bubble"]

    reader.command("scroll_chat", message_id=bookmark)
    other_room = reader.command("create_room", name="Another bookmarked room")
    assert other_room != room_id
    reader.command("open_room", room_id=room_id)
    assert reader.command("visible_read_position", room_id=room_id, expected=bookmark) == {
        "visible": bookmark, "stored": latest}
    reader.command("hide_chat")
    owner.command("send", message="Arrived while the room was hidden")
    reader.command("open_room", room_id=room_id)
    assert reader.command("visible_read_position", room_id=room_id, expected=bookmark)["visible"] == bookmark
    directory = reader.directory
    reader.close()
    reconnected = LiveClient({
        **users[1], "host": "127.0.0.1", "port": live_cluster.server.port,
        "use_encryption": live_cluster.server.encrypted,
        "system_status_refresh_interval_seconds": 1, "color_scheme": "light",
    }, directory, visible=False)
    try:
        assert reconnected.ready()["connected"]
        reconnected.command("open_room", room_id=room_id)
        assert reconnected.command("visible_read_position", room_id=room_id, expected=bookmark) == {
            "visible": bookmark, "stored": latest}
        wait_read_position(live_cluster, room_id, users[1]["user_id"], latest)
    finally:
        reconnected.close()


# Dashboard status requires every client to be a super admin.
@pytest.mark.parametrize("live_database_seed", [False], ids=["all-super-admins"], indirect=True)
def test_three_clients_login_and_exchange_chat(live_cluster):
    clients = live_cluster.clients
    users = live_cluster.users
    expected_counts = {"connectedUsers": 3, "loggedInUsers": 3, "notLoggedInUsers": 0}
    for client in clients:
        assert client.command("status", expected=expected_counts) == expected_counts

    room_id = clients[0].command("create_room", name="Live multi-client chat")
    assert int(room_id) > 0
    clients[0].command("invite", user_ids=[user["user_id"] for user in users[1:]])
    for client in clients[1:]:
        assert client.command("join_room", room_id=room_id) == room_id
    assert clients[0].command("kick_permission", room_id=room_id, user_id=users[1]["user_id"]) is False
    assert clients[0].command("kick_request_rejected", room_id=room_id,
                              user_id=users[1]["user_id"]) == "NOT_AUTHORIZED"

    messages = []
    for index, (client, user) in enumerate(zip(clients, users), 1):
        message = f"Message {index} from live client {index}"
        client.command("send", message=message)
        messages.append({"fromUserId": user["user_id"], "message": message})
    for client in clients:
        assert client.command("messages", room_id=room_id, expected=messages) == messages
        assert client.command("no_polling") is True

    for index in range(12):
        message = f"Read-position history entry {index + 1}"
        clients[0].command("send", message=message)
        messages.append({"fromUserId": users[0]["user_id"], "message": message})

    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        latest = connection.execute("SELECT MAX(id) FROM Chat_Message").fetchone()[0]
    wait_read_position(live_cluster, room_id, users[1]["user_id"], latest)
    clients[1].command("hide_chat")
    message = "Pushed while client 2 is viewing another panel"
    clients[0].command("send", message=message)
    messages.append({"fromUserId": users[0]["user_id"], "message": message})
    assert clients[1].command("cached_messages", room_id=room_id, expected=messages) == messages
    wait_read_position(live_cluster, room_id, users[1]["user_id"], latest)
    assert clients[1].command("messages", room_id=room_id, expected=messages) == messages
    clients[1].command("scroll_chat")
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        latest = connection.execute("SELECT MAX(id) FROM Chat_Message").fetchone()[0]
    wait_read_position(live_cluster, room_id, users[1]["user_id"], latest)

    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        latest = connection.execute("SELECT MAX(id) FROM Chat_Message").fetchone()[0]
    wait_read_position(live_cluster, room_id, users[2]["user_id"], latest)
    clients[2].command("hide_chat")
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        restored_position = connection.execute(
            "SELECT lastReadMessageId FROM Chat_Room_Member WHERE roomId = ? AND userId = ?",
            (room_id, users[2]["user_id"])).fetchone()[0]
    for index in range(20):
        message = f"History entry {index + 1} - " + ("additional history " * 8)
        clients[0].command("send", message=message)
        messages.append({"fromUserId": users[0]["user_id"], "message": message.strip()})

    # Closing a UI must remove only its connection, not shut down the server or its peers.
    clients[-1].close()
    remaining = {"connectedUsers": 2, "loggedInUsers": 2, "notLoggedInUsers": 0}
    for client in clients[:-1]:
        assert client.command("status", expected=remaining) == remaining
    assert live_cluster.server.process.poll() is None
    offline_message = "Recover this message after reconnecting"
    clients[0].command("send", message=offline_message)
    messages.append({"fromUserId": users[0]["user_id"], "message": offline_message})
    user = users[-1]
    config = {
        **user, "host": "127.0.0.1", "port": live_cluster.server.port,
        "use_encryption": live_cluster.server.encrypted,
        "system_status_refresh_interval_seconds": 1, "color_scheme": "light"}
    reconnected = LiveClient(config, live_cluster.directory / "reconnected-client",
                             visible=False)
    try:
        assert reconnected.ready()["connected"]
        reconnected.command("open_room", room_id=room_id)
        assert reconnected.command("messages", room_id=room_id, expected=messages) == messages
        read_position = reconnected.command(
            "visible_read_position", room_id=room_id, expected=restored_position)
        assert read_position["stored"] == restored_position
        assert read_position["visible"] == restored_position
        assert reconnected.command("no_polling")
    finally:
        reconnected.close()


def test_member_can_leave_without_removing_the_room(live_cluster):
    owner, member, _ = live_cluster.clients
    member_id = live_cluster.users[1]["user_id"]
    room_id = owner.command("create_room", name="Room survives a member leaving")
    owner.command("invite", user_ids=[member_id])
    assert member.command("join_room", room_id=room_id) == room_id

    member.command("leave_room", room_id=room_id)

    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        statuses = dict(connection.execute(
            "SELECT CAST(userId AS TEXT), status FROM Chat_Room_Member WHERE roomId = ?", (room_id,)))
    assert statuses == {live_cluster.users[0]["user_id"]: "JOINED", member_id: "LEFT"}
    owner.command("send", message="The room remains open")
