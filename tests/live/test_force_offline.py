# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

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
            members = users[2:] if "protected_super_admin" in request.node.name else users[1:]
            for member in members:
                user = stored_user(connection, member["user_id"])
                user["assignedRoleIds"] = [str(role_id)]
                connection.execute("UPDATE Property SET value = ? WHERE id = ?",
                                   (encode(user), member["user_id"]))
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
    assert admin.command("status", expected=counts(2)) == counts(2)
    assert_users(admin, online(NAMES, **{"Live.3": False}))
    assert not banned(live_cluster, users[2])

    returning = relaunch(live_cluster, users[2], "client-3-returning")
    try:
        assert returning.ready()["connected"] is True
        assert admin.command("status", expected=counts(3)) == counts(3)
        assert_users(admin, ALL_ONLINE)
    finally:
        returning.close()
    admin.command("screenshot")


def test_forced_offline_with_ban_blocks_logon_and_self_force_is_rejected(live_cluster):
    admin, second, third = live_cluster.clients
    users = live_cluster.users
    assert_users(admin, ALL_ONLINE)

    assert not admin.command("force_offline_enabled", usernames=["Live.1"])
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
    live_cluster.server.close()
    live_cluster.server.start()
    after_restart = relaunch(live_cluster, users[1], "client-2-banned-after-restart")
    try:
        with pytest.raises(RuntimeError, match="User is banned"):
            after_restart.ready()
    finally:
        after_restart.close()


def test_protected_super_admin_and_mixed_selection_cannot_be_forced_offline(live_cluster):
    admin, other_admin, member = live_cluster.clients
    assert_users(admin, ALL_ONLINE)
    for names in (["Live.1"], ["Live.2"], ["Live.1", "Live.3"], ["Live.2", "Live.3"]):
        assert not admin.command("force_offline_enabled", usernames=names)
    assert admin.command("force_offline_enabled", usernames=["Live.3"])
    for client in (admin, other_admin, member):
        assert client.command("connection_state")["connected"] is True
    assert not any(banned(live_cluster, user) for user in live_cluster.users)


def test_non_super_admin_cannot_force_users_offline(live_cluster):
    admin, target, member = live_cluster.clients
    users = live_cluster.users
    assert_users(member, ALL_ONLINE)

    assert member.command("force_offline_available", usernames=["Live.2"]) is False
    for client in live_cluster.clients:
        assert client.command("connection_state")["connected"] is True
    assert admin.command("status", expected=counts(3)) == counts(3)
    assert not banned(live_cluster, users[1])
    assert admin.command("force_offline", usernames=["Live.2"]) == "Forced 1 user(s) offline - 3 users"
    assert member.command("observe_user_list", expected={"Live.2": False})["Live.2"]["online"] is False
    member.command("screenshot")


def test_open_user_list_refreshes_when_presence_push_is_unavailable(live_cluster):
    _, observer, target = live_cluster.clients
    assert_users(observer, ALL_ONLINE)
    assert observer.command("user_list_disable_push") == {"remote": False}
    target.close()
    assert observer.command("observe_user_list", expected={"Live.3": False}, timeout=5)["Live.3"]["online"] is False
    returning = relaunch(live_cluster, live_cluster.users[2], "presence-without-push")
    try:
        assert returning.ready()["connected"] is True
        assert observer.command("observe_user_list", expected={"Live.3": True}, timeout=5)["Live.3"]["online"] is True
    finally:
        returning.close()


def test_remote_user_list_refreshes_when_presence_push_is_unavailable(live_cluster):
    observer, target, remote_account = live_cluster.clients
    remote_account.close()
    observer.command("remote_connection_setup", name="Remote station",
                     address=f"127.0.0.1:{live_cluster.server.port}", **live_cluster.users[2])
    assert observer.command("remote_connection_attempt")
    assert_users(observer, ALL_ONLINE)
    assert observer.command("user_list_disable_push") == {"remote": True}
    target.close()
    assert observer.command("observe_user_list", expected={"Live.2": False}, timeout=5)["Live.2"]["online"] is False
    returning = relaunch(live_cluster, live_cluster.users[1], "remote-presence-without-push")
    try:
        assert returning.ready()["connected"] is True
        assert observer.command("observe_user_list", expected={"Live.2": True}, timeout=5)["Live.2"]["online"] is True
    finally:
        returning.close()


def test_presence_push_and_connection_history_survive_disconnect_and_restart(live_cluster):
    admin, observer, target = live_cluster.clients
    target_user = live_cluster.users[2]
    assert_users(observer, ALL_ONLINE)
    assert observer.command("user_list_disable_poll")
    stale = admin.command("admin_users_load", user_id=target_user["user_id"])
    assert admin.command("force_offline", usernames=["Live.3"]) == "Forced 1 user(s) offline - 3 users"
    target.command("connection_state", connected=False)
    offline = observer.command("observe_user_list", expected={"Live.3": False}, timeout=5)["Live.3"]
    assert offline["last_connection"] != "Never"
    assert offline["last_ip"].lstrip("/").startswith("127.0.0.1:")

    returning = relaunch(live_cluster, target_user, "presence-returning")
    try:
        assert returning.ready()["connected"] is True
        online_row = observer.command("observe_user_list", expected={"Live.3": True}, timeout=5)["Live.3"]
        assert online_row["last_ip"] != offline["last_ip"]
    finally:
        returning.close()
    offline_again = observer.command("observe_user_list", expected={"Live.3": False}, timeout=5)["Live.3"]
    assert offline_again["last_ip"] == online_row["last_ip"]
    assert offline_again["last_connection"] == online_row["last_connection"]
    assert stale["last_ip"] == offline["last_ip"]
    admin.command("admin_user_save", user_id=target_user["user_id"], first_name="Live", last_name="Three")
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        saved = stored_user(connection, target_user["user_id"])
    assert saved["ipAddress"] == offline_again["last_ip"]
    assert saved["lastLogIn"] == offline_again["last_connection"]

    live_cluster.server.close()
    live_cluster.server.start()
    restarted = relaunch(live_cluster, live_cluster.users[1], "presence-after-restart")
    try:
        assert restarted.ready()["connected"] is True
        persisted = assert_users(restarted, {"Live.Three": False})
        observed = restarted.command("observe_user_list", expected={"Live.Three": False})["Live.Three"]
        assert persisted["Live.Three"]["online"] is False
        assert observed["last_ip"] == offline_again["last_ip"]
        assert observed["last_connection"] == offline_again["last_connection"]
    finally:
        restarted.close()
