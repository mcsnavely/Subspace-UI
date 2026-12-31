# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json
import sqlite3

import pytest


@pytest.fixture
def live_database_seed():
    def seed(database, users):
        with sqlite3.connect(database) as connection:
            role_id, = connection.execute(
                "SELECT p.id FROM Property p JOIN PropertyGroup g ON g.id=p.groupId "
                "WHERE g.name='roles' AND p.name='NormalUsersRole'").fetchone()
            user_id = users[2]["user_id"]
            value, = connection.execute("SELECT value FROM Property WHERE id=?", (user_id,)).fetchone()
            account = json.loads(base64.b64decode(value))
            account["assignedRoleIds"] = [str(role_id)]
            connection.execute("UPDATE Property SET value=? WHERE id=?",
                               (base64.b64encode(json.dumps(account).encode()).decode(), user_id))
    return seed


def test_duplicate_user_and_remote_connection_lifecycle(live_cluster):
    client, administrator, existing = live_cluster.clients
    user = live_cluster.users[2]
    client.command("remote_connection_setup", name="Remote station",
                   address=f"localhost:{live_cluster.server.port}", **user)
    error = client.command("remote_connection_attempt", expect_error=True)
    assert "already connected" in error
    assert existing.command("connection_state")["connected"] is True

    existing.close()
    administrator.command("user_list", expected={"Live.3": False})
    assert client.command("remote_connection_attempt")
    administrator.command("user_list", expected={"Live.3": True})
    administrator.command("force_offline", usernames=["Live.3"])
    assert "lost" in client.command("remote_connection_lost")
    administrator.command("user_list", expected={"Live.3": False})
    assert client.command("remote_connection_attempt")
    assert client.command("remote_connection_disconnect")
