import base64
import json
import sqlite3

import pytest


@pytest.fixture
def live_database_seed(request):
    def seed(database, users):
        with sqlite3.connect(database) as connection:
            groups = dict(connection.execute("SELECT name,id FROM PropertyGroup"))
            for user, role_name in zip(users[1:], ("NormalUsersRole", "TrialUsersRole")):
                role_id, = connection.execute(
                    "SELECT id FROM Property WHERE groupId=? AND name=?", (groups["roles"], role_name)).fetchone()
                value, = connection.execute("SELECT value FROM Property WHERE id=?", (user["user_id"],)).fetchone()
                payload = json.loads(base64.b64decode(value))
                payload["assignedRoleIds"] = [str(role_id)]
                connection.execute(
                    "UPDATE Property SET value=? WHERE id=?",
                    (base64.b64encode(json.dumps(payload).encode()).decode(), user["user_id"]))
            if request.node.callspec.params["legacy_catalog"]:
                connection.execute(
                    "DELETE FROM AvailableServices WHERE componentName NOT IN ('ChatComponent','SixDegreesComponent')")
    return seed


@pytest.mark.parametrize("legacy_catalog", [False, True], ids=["fresh-seed", "legacy-catalog"])
def test_available_services_lists_every_authorized_action_for_each_seeded_role(live_cluster, legacy_catalog):
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        catalog = {(component, action) for component, action in connection.execute(
            "SELECT componentName,targetAction FROM AvailableServices")}
        mappings = {(component, action): field for component, action, field in connection.execute(
            "SELECT component,action,fieldName FROM RoleFieldMapping")}
        roles = {
            name: json.loads(base64.b64decode(value))
            for name, value in connection.execute(
                "SELECT p.name,p.value FROM Property p JOIN PropertyGroup g ON g.id=p.groupId WHERE g.name='roles'")
        }

    assert ("AdminComponent", "GET_ALL_USERS") in catalog
    assert ("FileComponent", "WRITE_FILE_CHUNK") in catalog
    assert ("MessageBoardComponent", "MARK_MESSAGE_READ") in catalog
    assert ("AddressBookComponent", "GET_ALL_ENTRIES") in catalog
    assert ("AvailableServicesComponent", "GET_AVAILABLE_SERVICES") in catalog
    for client, role_name in zip(
            live_cluster.clients, ("SuperAdminRole", "NormalUsersRole", "TrialUsersRole")):
        role = {field.lower(): value for field, value in roles[role_name].items()}
        expected = set()
        for component, action in catalog:
            if role["superadmin"] or (component == "PluginComponent" and action == "GET_PLUGINS"):
                expected.add((component, action))
            elif component != "PluginComponent" and (component, action) != ("AdminComponent", "COMPACT_DATABASE"):
                field = mappings.get((component, action), "").lower()
                if role.get(field) is True:
                    expected.add((component, action))
        services = client.command("available_services")
        actual = [(entry["componentName"], entry["targetAction"]) for entry in services]
        assert actual == sorted(expected), role_name
        assert all(entry["id"] > 0 and entry["description"] for entry in services)

    normal = live_cluster.clients[1].command("available_services")
    normal_actions = {(entry["componentName"], entry["targetAction"]) for entry in normal}
    assert ("AdminComponent", "GET_ALL_USERS") in normal_actions
    assert ("ChatComponent", "START_ROOM") in normal_actions
    assert ("FileComponent", "BEGIN_FILE_UPLOAD") in normal_actions
    assert ("AdminComponent", "SHUTDOWN") not in normal_actions
    assert ("PluginComponent", "BEGIN_INSTALL") not in normal_actions
    trial = live_cluster.clients[2].command("available_services")
    assert ("ChatComponent", "START_ROOM") not in {
        (entry["componentName"], entry["targetAction"]) for entry in trial}
