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
def live_database_seed(request):
    no_reviewers = getattr(request, "param", False)

    def seed(database, users):
        with sqlite3.connect(database) as connection:
            member = users[2]
            role_id, = connection.execute("SELECT id FROM Property WHERE name = 'NormalUsersRole'").fetchone()
            for account in users if no_reviewers else [member]:
                user_id = account["user_id"]
                value, = connection.execute("SELECT value FROM Property WHERE id = ?", (user_id,)).fetchone()
                user = json.loads(base64.b64decode(value))
                user["assignedRoleIds"] = [str(role_id)]
                connection.execute("UPDATE Property SET id = ?, value = ? WHERE id = ?",
                                   (8 if account is member else user_id,
                                    base64.b64encode(json.dumps(user).encode()).decode(), user_id))
            member["user_id"] = "8"
            if no_reviewers:
                connection.executemany(
                    "INSERT INTO RoleFieldMapping (component, action, fieldName) "
                    "VALUES ('AddressBookComponent', ?, 'ConnectRemotely')",
                    [("GET_ALL_ENTRIES",), ("ADD_ENTRY",)])
    return seed


def test_approval_requires_selected_non_admin_role(live_cluster):
    client, other_admin, _ = live_cluster.clients
    client.command("guest_access_request", name="Guest Station",
                   address=f"127.0.0.1:{live_cluster.server.port}",
                   form=("Guest", "Visitor", "guest@example.com", "Please approve"))
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        notification_id, = connection.execute(
            "SELECT id FROM Notification WHERE subject = 'Request for Access'").fetchone()
        recipients = connection.execute(
            "SELECT toUserPropertyId FROM NotificationTo WHERE notificationId = ?", (notification_id,))
        assert {str(user_id) for user_id, in recipients} == {user["user_id"] for user in live_cluster.users[:2]}
    assert str(other_admin.command("await_registration_notification")) == str(notification_id)
    assert "accepted user role" in client.command("review_registration", approve=True)["status"].lower()
    initial = client.command("accepted_user_role")
    assert initial["selected"] is None
    assert initial["prompted"]
    assert "SuperAdminRole" not in initial["roles"]
    role_id = client.command("accepted_user_role", role="NormalUsersRole")["role_id"]
    settings = other_admin.command("accepted_user_role")
    assert settings["selected"] == role_id, settings
    assert client.command("review_registration", approve=True)["status"] == "Access decision submitted."
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        value, = connection.execute("SELECT value FROM Property WHERE name = 'Guest.Visitor'").fetchone()
        user = json.loads(base64.b64decode(value))
        assert user["assignedRoleIds"] == [role_id]
        stored, = connection.execute(
            "SELECT value FROM Property WHERE name = 'AcceptedUserRole'").fetchone()
        assert stored == role_id


def test_admin_rejects_guest_request_without_creating_an_account(live_cluster, qtbot):
    client = live_cluster.clients[0]
    client.command("guest_access_request", name="Guest Station",
                   address=f"127.0.0.1:{live_cluster.server.port}",
                   form=("Rejected", "Visitor", "rejected@example.com", "Please review"))
    result = client.command("review_registration", approve=False)
    assert result["status"] == "Access decision submitted."

    def request_removed():
        with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
            return connection.execute(
                "SELECT 1 FROM Notification WHERE id = ?", (result["notification_id"],)).fetchone() is None

    qtbot.waitUntil(request_removed, timeout=5000)
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        assert connection.execute(
            "SELECT 1 FROM Property WHERE name = ?", ("Rejected.Visitor",)).fetchone() is None


@pytest.mark.parametrize("live_database_seed", [True], indirect=True, ids=["no-reviewer"])
def test_guest_sees_an_error_when_no_admin_can_receive_the_request(live_cluster):
    error = live_cluster.clients[0].command(
        "guest_access_request", name="Guest Station", address=f"127.0.0.1:{live_cluster.server.port}",
        form=("Guest", "Visitor", "guest@example.com", "Please approve"), expect_error=True)
    assert "No administrator is available" in error
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        assert connection.execute(
            "SELECT id FROM Notification WHERE subject = 'Request for Access'").fetchone() is None
