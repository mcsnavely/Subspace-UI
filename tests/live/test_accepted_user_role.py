import base64
import json
import sqlite3

import pytest


@pytest.fixture
def live_database_seed():
    def seed(database, users):
        with sqlite3.connect(database) as connection:
            connection.execute("UPDATE Property SET id = 8 WHERE id = ?", (users[0]["user_id"],))
        users[0]["user_id"] = "8"
    return seed


def test_approval_requires_selected_non_admin_role(live_cluster):
    client = live_cluster.clients[0]
    client.command("guest_access_request", name="Guest Station",
                   address=f"127.0.0.1:{live_cluster.server.port}",
                   form=("Guest", "Visitor", "guest@example.com", "Please approve"))
    assert "accepted user role" in client.command("approve_registration").lower()
    initial = client.command("accepted_user_role")
    assert initial["selected"] is None
    assert initial["prompted"]
    assert "SuperAdminRole" not in initial["roles"]
    role_id = client.command("accepted_user_role", role="NormalUsersRole")["role_id"]
    other_admin = live_cluster.clients[1].command("accepted_user_role")
    assert other_admin["selected"] == role_id, other_admin
    assert "submitted" in client.command("approve_registration").lower()
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        value, = connection.execute("SELECT value FROM Property WHERE name = 'Guest.Visitor'").fetchone()
        user = json.loads(base64.b64decode(value))
        assert user["assignedRoleIds"] == [role_id]
        stored, = connection.execute(
            "SELECT value FROM Property WHERE name = 'AcceptedUserRole'").fetchone()
        assert stored == role_id
