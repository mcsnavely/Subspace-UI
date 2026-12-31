# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json
import sqlite3
import time

import pytest


@pytest.fixture
def live_chat_room_retention_days(request):
    return getattr(request, "param", None)


@pytest.fixture
def live_database_seed():
    def seed(database, users):
        now = int(time.time() * 1000)
        old = now - 40 * 86400000
        recent = now - 5 * 86400000
        intermediate = now - 20 * 86400000
        with sqlite3.connect(database) as db:
            roles = db.execute(
                "SELECT id,value FROM Property WHERE groupId=(SELECT id FROM PropertyGroup WHERE name='roles')"
            ).fetchall()
            role = json.loads(base64.b64decode(roles[0][1]))
            role.update({key: True for key, value in role.items() if isinstance(value, bool)})
            role.update({"name": "compact-test-member", "superAdmin": False})
            regular = db.execute(
                "INSERT INTO Property (groupId,name,value) VALUES "
                "((SELECT id FROM PropertyGroup WHERE name='roles'),?,?)",
                ("compact-test-member", base64.b64encode(json.dumps(role).encode()).decode())).lastrowid
            third_id = users[2]["user_id"]
            value = db.execute("SELECT value FROM Property WHERE id=?", (third_id,)).fetchone()[0]
            account = json.loads(base64.b64decode(value))
            account["assignedRoleIds"] = [str(regular)]
            db.execute("UPDATE Property SET value=? WHERE id=?",
                       (base64.b64encode(json.dumps(account).encode()).decode(), third_id))
            db.executemany(
                "INSERT INTO Chat_Room (id,roomName,createdByUserId,createdAtEpochMs) VALUES (?,?,?,?)",
                [(101, "Old messages", users[0]["user_id"], old),
                 (102, "Old empty", users[0]["user_id"], old),
                 (103, "Recent empty", users[0]["user_id"], recent),
                 (104, "Active messages", users[0]["user_id"], old),
                 (105, "Twenty-day empty", users[0]["user_id"], intermediate)])
            db.executemany(
                "INSERT INTO Chat_Message (roomId,roomKey,fromUserId,message,createdAtEpochMs) VALUES (?,?,?,?,?)",
                [(101, "Old messages", users[0]["user_id"], "old", old),
                 (104, "Active messages", users[0]["user_id"], "active", recent)])
            db.executemany(
                "INSERT INTO Chat_Room_Member (roomId,userId,status,inviteNotified,lastReadMessageId,"
                "lastReadEpochMs,lastUpdatedEpochMs) VALUES (?,?,'JOINED',1,0,0,?)",
                [(room, users[0]["user_id"], now) for room in (101, 102, 103, 104)])
            for number, room_id in ((201, 101), (202, 104)):
                db.execute("INSERT INTO Notification (id,from_,subject,message) VALUES (?,?,'Chat Room Invitation',?)",
                           (number, users[0]["user_id"], json.dumps({"type": "chat_invite", "roomId": room_id})))
                db.execute(
                    "INSERT INTO NotificationTo (notificationId,toUserPropertyId,unread) VALUES (?,?,0)",
                    (number, users[0]["user_id"]))
    return seed


@pytest.mark.parametrize("live_chat_room_retention_days,remaining", [
    (None, [103, 104, 105]), (15, [103, 104]),
], indirect=["live_chat_room_retention_days"])
def test_compact_button_cleans_stale_rooms_and_denies_non_admin(
        live_cluster, live_chat_room_retention_days, remaining):
    first, second, third = live_cluster.clients
    first.command("open_room", room_id="101")
    second.command("admin_open_room", room_id="101")
    denied = third.command("compact_database", expect_denied=True)
    assert denied["success"] is False
    assert "NOT_AUTHORIZED" in denied["message"]
    assert denied["last_compact"] == denied["previous"] == ""
    result = first.command("compact_database")
    assert result["success"] is True
    assert first.command("room_deleted", room_id=101)
    assert second.command("room_deleted", room_id=101, active=True)
    assert "{} chat rooms".format(5 - len(remaining)) in result["message"]
    assert result["previous"] == ""
    assert result["last_compact"]
    assert "Never" not in result["rendered"]
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as db:
        assert db.execute("SELECT id FROM Chat_Room ORDER BY id").fetchall() == [(room,) for room in remaining]
        assert db.execute("SELECT DISTINCT roomId FROM Chat_Message").fetchall() == [(104,)]
        assert db.execute("SELECT roomId FROM Chat_Room_Member ORDER BY roomId").fetchall() == [(103,), (104,)]
        assert db.execute("SELECT id FROM Notification ORDER BY id").fetchall() == [(202,)]
        assert db.execute("SELECT notificationId FROM NotificationTo").fetchall() == [(202,)]
    noop = second.command("compact_database")
    assert noop["success"] is True
    assert "0 chat rooms" in noop["message"]
    assert noop["previous"] == ""
    assert noop["last_compact"]
    state = first.command("compact_state")
    assert state["retention_days"] == (live_chat_room_retention_days or 30)
    assert state["last_compact"] == state["persisted"] == result["last_compact"]
    assert not state["pending"]
    assert str(live_cluster.directory / "client-1") in state["settings_file"]
    first.command("system_statistics", expected={"totalChatRooms": len(remaining)})


def snapshot(database):
    with sqlite3.connect(database) as db:
        return {table: db.execute("SELECT * FROM {} ORDER BY id".format(table)).fetchall()
                for table in ("Chat_Room", "Chat_Message", "Chat_Room_Member", "Notification", "NotificationTo")}


def test_cancelling_compact_keeps_database_and_timestamp_unchanged(live_cluster):
    first = live_cluster.clients[0]
    database = live_cluster.directory / "subspace_db.sqlite"
    before = snapshot(database)
    result = first.command("compact_database", cancel=True)
    assert result == {"cancelled": True, "previous": "", "last_compact": ""}
    assert snapshot(database) == before
    assert first.command("compact_state")["persisted"] == ""


def test_failed_compact_rolls_back_related_rows_and_preserves_last_success(live_cluster):
    first = live_cluster.clients[0]
    database = live_cluster.directory / "subspace_db.sqlite"
    success = first.command("compact_database")
    assert success["success"] is True
    with sqlite3.connect(database) as db:
        db.execute("UPDATE Chat_Room SET createdAtEpochMs=1 WHERE id=104")
        db.execute("UPDATE Chat_Message SET createdAtEpochMs=1 WHERE roomId=104")
        db.execute("CREATE TRIGGER reject_compact BEFORE DELETE ON Chat_Room "
                   "BEGIN SELECT RAISE(ABORT, 'live compact rollback test'); END")
    before = snapshot(database)
    try:
        failed = first.command("compact_database")
        assert failed["success"] is False
        assert "INTERNAL_ERROR" in failed["message"]
        assert failed["last_compact"] == failed["previous"] == success["last_compact"]
        assert snapshot(database) == before
        state = first.command("compact_state")
        assert state["persisted"] == success["last_compact"]
        assert not state["pending"]
    finally:
        with sqlite3.connect(database) as db:
            db.execute("DROP TRIGGER reject_compact")
    retry = first.command("compact_database")
    assert retry["success"] is True
    assert "1 chat rooms" in retry["message"]
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT id FROM Chat_Room ORDER BY id").fetchall() == [(103,), (105,)]
        assert db.execute("SELECT * FROM Chat_Message").fetchall() == []
        assert db.execute("SELECT * FROM Chat_Room_Member ORDER BY id").fetchall() == [
            row for row in before["Chat_Room_Member"] if row[1] == 103]
        assert db.execute("SELECT * FROM Notification").fetchall() == []
        assert db.execute("SELECT * FROM NotificationTo").fetchall() == []
