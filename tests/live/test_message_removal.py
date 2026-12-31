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
            groups = dict(connection.execute("SELECT name, id FROM PropertyGroup"))
            role_value, = connection.execute(
                "SELECT value FROM Property WHERE groupId = ?", (groups["roles"],)).fetchone()
            role = json.loads(base64.b64decode(role_value))
            role.update({key: True for key, value in role.items() if isinstance(value, bool)})
            role.update({"name": "live-message-member", "superAdmin": False})
            encode = lambda value: base64.b64encode(json.dumps(value).encode()).decode()
            role_id = connection.execute(
                "INSERT INTO Property (groupId, name, value) VALUES (?, ?, ?)",
                (groups["roles"], role["name"], encode(role))).lastrowid
            user_value, = connection.execute("SELECT value FROM Property WHERE id = ?",
                                             (users[2]["user_id"],)).fetchone()
            user = json.loads(base64.b64decode(user_value))
            user["assignedRoleIds"] = [str(role_id)]
            connection.execute("UPDATE Property SET value = ? WHERE id = ?",
                               (encode(user), users[2]["user_id"]))
            connection.execute("INSERT INTO Topic (id, name) VALUES (42, 'Removal board')")
            connection.execute("INSERT INTO Thread (id, name, topicId) VALUES (7, 'Discussion', 42)")
            for message_id, private in ((101, 1), (102, 1), (103, 0), (104, 0), (105, 0)):
                connection.execute(
                    "INSERT INTO Message (id, title, body, authorUserId, isPrivate, threadId) "
                    "VALUES (?, ?, 'Body', ?, ?, 7)",
                    (message_id, f'Message {message_id}', users[0]["user_id"], private))
            for message_id, user_indexes in ((101, (1, 2)), (102, (1, 2)), (103, (1, 2)),
                                             (104, (2,))):
                for index in user_indexes:
                    connection.execute(
                        "INSERT INTO MessageRecipient (userId, uuid, isRead, messageId) VALUES (?, ?, 0, ?)",
                        (users[index]["user_id"], f'{message_id}-{index}', message_id))
    return seed


def stored(cluster, message_id):
    with sqlite3.connect(cluster.directory / "subspace_db.sqlite") as connection:
        message = connection.execute("SELECT id FROM Message WHERE id = ?", (message_id,)).fetchone()
        recipients = [str(row[0]) for row in connection.execute(
            "SELECT userId FROM MessageRecipient WHERE messageId = ? ORDER BY userId", (message_id,))]
    return message is not None, recipients


def test_message_removal_respects_recipient_and_superadmin_rules(live_cluster):
    admin, recipient_admin, ordinary = live_cluster.clients
    users = live_cluster.users
    def remove(client, message_id, rejected=False, remains=False):
        return client.command("board_remove", topic="Removal board", thread="Discussion",
                              message_id=message_id, rejected=rejected, remains=remains)

    remove(ordinary, 101)
    assert stored(live_cluster, 101) == (True, [str(users[1]["user_id"])])
    remove(recipient_admin, 101)
    assert stored(live_cluster, 101) == (False, [])

    remove(recipient_admin, 102, remains=True)
    assert stored(live_cluster, 102) == (True, [str(users[2]["user_id"])])
    remove(admin, 102)
    assert stored(live_cluster, 102) == (False, [])

    assert remove(ordinary, 103, rejected=True)
    assert stored(live_cluster, 103) == (True, sorted(str(users[i]["user_id"]) for i in (1, 2)))
    remove(recipient_admin, 103, remains=True)
    assert stored(live_cluster, 103) == (True, [str(users[2]["user_id"])])
    assert remove(ordinary, 104, rejected=True)
    assert remove(ordinary, 105, rejected=True)
    remove(admin, 103)
    remove(admin, 104)
    remove(admin, 105)
    assert all(stored(live_cluster, message_id) == (False, []) for message_id in (103, 104, 105))
