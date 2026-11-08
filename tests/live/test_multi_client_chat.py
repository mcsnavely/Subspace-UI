import sqlite3
import time
import json
import base64

import pytest

from tests.live.harness import LiveClient


@pytest.fixture
def live_database_seed():
    def seed(database, users):
        with sqlite3.connect(database) as connection:
            groups = dict(connection.execute("SELECT name, id FROM PropertyGroup"))
            role_value, = connection.execute(
                "SELECT value FROM Property WHERE groupId = ?", (groups["roles"],)).fetchone()
            role = json.loads(base64.b64decode(role_value))
            role.update({key: True for key, value in role.items() if isinstance(value, bool)})
            role.update({"name": "live-chat-member", "superAdmin": False})
            member_role_id = connection.execute(
                "INSERT INTO Property (groupId, name, value) VALUES (?, ?, ?)",
                (groups["roles"], "live-chat-member",
                 base64.b64encode(json.dumps(role).encode("utf-8")).decode("ascii"))).lastrowid
            user_id = users[0]["user_id"]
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


def test_super_admin_can_read_rooms_created_by_other_users(live_cluster):
    clients = live_cluster.clients
    room_id = clients[0].command("create_room", name="Administrator-visible room")
    assert int(room_id) > 0
    clients[0].command("send", message="Visible to the super administrator")

    controls = clients[1].command("admin_open_room", room_id=room_id)

    assert controls == {"send_enabled": False, "input_enabled": False}
    expected = [{"fromUserId": live_cluster.users[0]["user_id"],
                 "message": "Visible to the super administrator"}]
    assert clients[1].command("messages", room_id=room_id, expected=expected) == expected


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
        read_position = reconnected.command("visible_read_position", room_id=room_id)
        assert read_position["stored"] == restored_position
        assert read_position["visible"] == restored_position
        assert reconnected.command("no_polling")
    finally:
        reconnected.close()

    clients[0].command("kick_user", room_id=room_id, user_id=users[1]["user_id"])
    assert clients[1].command("room_kicked", room_id=room_id) is True
    clients[0].command("invite", user_ids=[users[1]["user_id"]])
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        invite_rows = connection.execute(
            "SELECT n.message FROM Notification n JOIN NotificationTo t "
            "ON t.notificationId = n.id "
            "WHERE n.subject = 'Chat Room Invitation' AND t.toUserPropertyId = ?",
            (users[1]["user_id"],)).fetchall()
    assert any(json.loads(row[0]).get("roomId") == int(room_id) for row in invite_rows)
    clients[0].command("kick_user", room_id=room_id, user_id=users[1]["user_id"])
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        status = connection.execute(
            "SELECT status FROM Chat_Room_Member WHERE roomId = ? AND userId = ?",
            (room_id, users[1]["user_id"])).fetchone()[0]
        invite_rows = connection.execute(
            "SELECT n.message FROM Notification n JOIN NotificationTo t "
            "ON t.notificationId = n.id "
            "WHERE n.subject = 'Chat Room Invitation' AND t.toUserPropertyId = ?",
            (users[1]["user_id"],)).fetchall()
    assert status == "IGNORED"
    assert not any(json.loads(row[0]).get("roomId") == int(room_id) for row in invite_rows)
