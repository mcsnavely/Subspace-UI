import sqlite3
import time

from tests.live.harness import LiveClient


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
        assert reconnected.command("no_polling")
    finally:
        reconnected.close()
