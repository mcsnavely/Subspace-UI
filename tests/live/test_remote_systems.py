# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from contextlib import closing
import hmac
import sqlite3

import pytest

from tests.live.harness import LiveClient


@pytest.fixture
def live_database_seed(request):
    def seed(database, users):
        with sqlite3.connect(database) as connection:
            connection.execute("DELETE FROM RemoteLogin")
            connection.execute("DELETE FROM AddressBook")
            connection.execute(
                "INSERT INTO AddressBook (id, systemName, ipAddress) VALUES (?, ?, ?)",
                (10, "Visible System", "127.0.0.1:800"))
            if getattr(request, "param", False):
                connection.executemany(
                    "INSERT INTO AddressBook (id, systemName, ipAddress) VALUES (?, ?, ?)",
                    [(11, "Second System", "127.0.0.1:801"),
                     (12, "Third System", "127.0.0.1:802")])
            connection.executemany(
                "INSERT INTO RemoteLogin (addressId, userId, userName, password) VALUES (?, ?, ?, ?)",
                ((address_id, "orphan-user", "Orphan Login", "orphan-password")
                 for address_id in (101, 102, 103)))
    return seed


@pytest.mark.parametrize("live_database_seed", [True], indirect=True)
def test_deleting_remote_systems_selects_first_and_clears_last(live_cluster):
    client = live_cluster.clients[0]
    with closing(sqlite3.connect(live_cluster.directory / "subspace_db.sqlite")) as connection:
        for remaining in (2, 1, 0):
            result = client.command("remote_system_delete", index=1 if remaining == 2 else 0,
                                    initial_count=remaining + 1)
            assert result["count"] == remaining
            assert result["selected"] == (result["first"] if remaining else None)
            assert result["selected"] != result["removed"]
            assert result["actions_enabled"] == [bool(remaining)] * 3
            assert connection.execute("SELECT COUNT(*) FROM AddressBook").fetchone()[0] == remaining
            assert connection.execute("SELECT COUNT(*) FROM AddressBook WHERE id = ?",
                                      (int(result["removed"].split(": ", 1)[0]),)).fetchone()[0] == 0


def test_remote_system_add_and_update_persist_through_ui(live_cluster):
    admin = live_cluster.clients[0]
    database = live_cluster.directory / "subspace_db.sqlite"
    request = {
        "name": 'Live "Remote" Station',
        "ip_address": "bbs.example.com:1776",
        "user_id": 'user"\\id',
        "user_name": 'name "quoted" \\ value',
        "password": 'pass"\\word',
        "updated_name": 'Live "Remote" Station Updated',
        "updated_ip_address": "updated.example.com:1777",
        "updated_user_id": 'updated"\\id',
        "updated_user_name": 'updated "name" \\ value',
        "updated_password": 'updated"\\pass',
    }

    assert admin.command("remote_system_crud", **request) == {"updated": True}

    for client in live_cluster.clients:
        client.close()
    live_cluster.server.close()
    live_cluster.server.start()

    restarted_client = LiveClient({
        **live_cluster.users[0],
        "host": "127.0.0.1",
        "port": live_cluster.server.port,
        "use_encryption": live_cluster.server.encrypted,
        "system_status_refresh_interval_seconds": 1,
        "color_scheme": "light",
        "message_poll_interval_seconds": 300,
        "plugin_path": str(live_cluster.directory / "client-restarted" / "plugin-modules"),
    }, live_cluster.directory / "client-restarted")
    try:
        assert restarted_client.ready()["connected"] is True
        loaded = restarted_client.command(
            "remote_system_loaded", name=request["updated_name"], password=request["updated_password"])
    finally:
        restarted_client.close()

    assert loaded == {
        "name": request["updated_name"],
        "ip_address": request["updated_ip_address"],
        "user_id": request["updated_user_id"],
        "user_name": request["updated_user_name"],
        "password_matches": True,
    }

    with closing(sqlite3.connect(database)) as connection:
        address, = connection.execute(
            "SELECT id FROM AddressBook WHERE systemName = ?",
            (request["updated_name"],)).fetchone()
        stored_address, stored_user_id, stored_user_name, stored_password = connection.execute(
            "SELECT a.ipAddress, r.userId, r.userName, r.password "
            "FROM AddressBook a JOIN RemoteLogin r ON r.addressId = a.id WHERE a.id = ?",
            (address,)).fetchone()

    assert stored_address == request["updated_ip_address"]
    assert stored_user_id == request["updated_user_id"]
    assert stored_user_name == request["updated_user_name"]
    assert hmac.compare_digest(stored_password, request["updated_password"])


def test_unlinked_logins_do_not_hide_address_book_fields(live_cluster):
    result = live_cluster.clients[0].command(
        "remote_system_loaded", name="Visible System", password="")

    assert result == {
        "name": "Visible System",
        "ip_address": "127.0.0.1:800",
        "user_id": "",
        "user_name": "",
        "password_matches": True,
    }
