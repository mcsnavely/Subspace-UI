import base64
import json
import sqlite3

import pytest

from tests.live.harness import LiveClient

NAMES = ["Live.1", "Live.2", "Live.3"]
ALL_ONLINE = {name: True for name in NAMES}
DISCONNECTED_STATE = {"connected": False, "statusbar": "Phase: not connected",
                      "system_status_visible": False, "client_enabled": False}


@pytest.fixture
def live_database_seed(request):
    def seed(database, users):
        if "non_super_admin" not in request.node.name:
            return
        # Give Live.3 an ordinary role: it can list users (ViewProps) but is not a super admin.
        with sqlite3.connect(database) as connection:
            groups = dict(connection.execute("SELECT name, id FROM PropertyGroup"))
            _, role_value = connection.execute(
                "SELECT id, value FROM Property WHERE groupId = ?", (groups["roles"],)).fetchone()
            role = json.loads(base64.b64decode(role_value))
            # The seeded super-admin role relies on superAdmin alone, so grant every ordinary permission.
            role.update({key: True for key, value in role.items() if isinstance(value, bool)})
            role.update({"name": "live-member", "superAdmin": False})
            role_id = connection.execute(
                "INSERT INTO Property (groupId, name, value) VALUES (?, ?, ?)",
                (groups["roles"], "live-member", encode(role))).lastrowid
            user = stored_user(connection, users[2]["user_id"])
            user["assignedRoleIds"] = [str(role_id)]
            connection.execute("UPDATE Property SET value = ? WHERE id = ?",
                               (encode(user), users[2]["user_id"]))
    return seed


def encode(value):
    return base64.b64encode(json.dumps(value).encode("utf-8")).decode("ascii")


def stored_user(connection, user_id):
    value, = connection.execute("SELECT value FROM Property WHERE id = ?", (user_id,)).fetchone()
    return json.loads(base64.b64decode(value))


def banned(cluster, user):
    with sqlite3.connect(cluster.directory / "subspace_db.sqlite") as connection:
        return bool(stored_user(connection, user["user_id"]).get("banned"))


def online(clients, **overrides):
    return {**ALL_ONLINE, **overrides}


def counts(connected):
    return {"connectedUsers": connected, "loggedInUsers": connected, "notLoggedInUsers": 0}


def relaunch(cluster, user, name):
    config = {
        **user, "host": "127.0.0.1", "port": cluster.server.port,
        "use_encryption": cluster.server.encrypted,
        "system_status_refresh_interval_seconds": 1, "color_scheme": "light",
        "message_poll_interval_seconds": 300}
    return LiveClient(config, cluster.directory / name, visible=False)


def assert_users(client, expected):
    listed = client.command("user_list", expected=expected)["users"]
    assert {name: listed[name]["online"] for name in expected} == expected
    return listed


def test_super_admin_forces_one_user_offline_and_peers_stay_connected(live_cluster):
    admin, peer, target = live_cluster.clients
    users = live_cluster.users
    listed = assert_users(admin, ALL_ONLINE)
    assert [listed[name]["id"] for name in NAMES] == [user["user_id"] for user in users]

    assert admin.command("force_offline", usernames=["Live.3"]) == "Forced 1 user(s) offline - 3 users"

    assert target.command("connection_state", connected=False) == DISCONNECTED_STATE
    # Every client shares 127.0.0.1, so only the exact ip:port connection may be closed.
    for client in (admin, peer):
        assert client.command("connection_state")["connected"] is True
        assert client.command("status", expected=counts(2)) == counts(2)
    assert_users(admin, online(NAMES, **{"Live.3": False}))
    assert not banned(live_cluster, users[2])

    returning = relaunch(live_cluster, users[2], "client-3-returning")
    try:
        assert returning.ready()["connected"] is True
        assert returning.command("status", expected=counts(3)) == counts(3)
        assert_users(admin, ALL_ONLINE)
    finally:
        returning.close()
    admin.command("screenshot")


def test_forced_offline_with_ban_blocks_logon_and_self_force_is_rejected(live_cluster):
    admin, second, third = live_cluster.clients
    users = live_cluster.users
    assert_users(admin, ALL_ONLINE)

    status = admin.command("force_offline", usernames=["Live.1"], expect_error=True)
    assert status == "Unable to force users offline: You cannot force yourself offline"
    assert admin.command("connection_state")["connected"] is True
    assert admin.command("status", expected=counts(3)) == counts(3)

    status = admin.command("force_offline", usernames=["Live.2", "Live.3"], ban=True)
    assert status == "Forced 2 user(s) offline, banned 2 - 3 users"
    for client in (second, third):
        assert client.command("connection_state", connected=False) == DISCONNECTED_STATE
    assert admin.command("status", expected=counts(1)) == counts(1)
    assert_users(admin, online(NAMES, **{"Live.2": False, "Live.3": False}))
    assert banned(live_cluster, users[1]) and banned(live_cluster, users[2])
    assert not banned(live_cluster, users[0])

    returning = relaunch(live_cluster, users[1], "client-2-banned")
    try:
        with pytest.raises(RuntimeError, match="User is banned"):
            returning.ready()
    finally:
        returning.close()
    assert admin.command("status", expected=counts(1)) == counts(1)
    assert_users(admin, online(NAMES, **{"Live.2": False, "Live.3": False}))


def test_non_super_admin_cannot_force_users_offline(live_cluster):
    admin, target, member = live_cluster.clients
    users = live_cluster.users
    assert_users(member, ALL_ONLINE)

    status = member.command("force_offline", usernames=["Live.2"], expect_error=True)
    assert status == "Unable to force users offline: Only super admins can force users offline"
    for client in live_cluster.clients:
        assert client.command("connection_state")["connected"] is True
    assert admin.command("status", expected=counts(3)) == counts(3)
    assert not banned(live_cluster, users[1])
    member.command("screenshot")
