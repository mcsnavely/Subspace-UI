# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json
import sqlite3

import pytest

# The server authorizes Welcome feed actions by rule instead of by RoleFieldMapping.
FEED_READ_ACTIONS = {"GET_WELCOME_FEED"}
FEED_PARTICIPATION_ACTIONS = {"COMMENT_ON_FEED_CARD", "UPDATE_FEED_COMMENT", "DELETE_FEED_COMMENT",
                              "REACT_TO_FEED_CARD", "REACT_TO_FEED_COMMENT"}
FEED_AUTHORING_ACTIONS = {"ADD_FEED_CARD", "UPDATE_FEED_CARD", "DELETE_FEED_CARD"}


def authorizing_field(component, action, mappings):
    if component == "WelcomeComponent" and action in FEED_READ_ACTIONS:
        return mappings.get(("WelcomeComponent", "GET_ALL_WELCOME_ENTRIES"), "")
    if component == "WelcomeComponent" and action in FEED_PARTICIPATION_ACTIONS:
        return "postToFeed"
    if component == "WelcomeComponent" and action in FEED_AUTHORING_ACTIONS:
        return ""
    return mappings.get((component, action), "")


@pytest.fixture
def legacy_catalog():
    return False


@pytest.fixture
def live_database_seed(legacy_catalog):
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
            if legacy_catalog:
                connection.execute(
                    "DELETE FROM AvailableServices WHERE componentName NOT IN ('ChatComponent','SixDegreesComponent')")
    return seed


def test_role_authorization_mapping_crud_changes_connected_users_permissions(live_cluster):
    admin, normal, trial = live_cluster.clients
    mapping = ("AdminComponent", "GET_SYSTEM_STATUS")
    database = live_cluster.directory / "subspace_db.sqlite"

    def advertised(client):
        return any((entry["componentName"], entry["targetAction"]) == mapping
                   for entry in client.command("available_services"))

    def stored():
        with sqlite3.connect(database) as connection:
            return connection.execute(
                "SELECT id, fieldName FROM RoleFieldMapping WHERE component=? AND action=?", mapping).fetchone()

    assert stored() is None
    assert not advertised(normal)
    created = admin.command("role_authorization", operation="create", mapping=mapping, field="ViewUsers")
    assert created == dict(id=created["id"], component=mapping[0], action=mapping[1], fieldName="ViewUsers")
    assert created["id"] > 0
    assert stored() == (created["id"], "ViewUsers")
    assert advertised(normal)
    assert not advertised(trial)
    counts = {"connectedUsers": 3, "loggedInUsers": 3, "notLoggedInUsers": 0}
    assert normal.command("status", expected=counts) == counts

    updated = admin.command("role_authorization", operation="update", mapping=mapping, field="SuperAdmin")
    assert updated == {**created, "fieldName": "SuperAdmin"}
    assert stored() == (created["id"], "SuperAdmin")
    assert not advertised(normal)

    assert admin.command("role_authorization", operation="delete", mapping=mapping) is None
    assert stored() is None
    assert not advertised(normal)
    assert advertised(admin)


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
                field = authorizing_field(component, action, mappings).lower()
                if role.get(field) is True:
                    expected.add((component, action))
        services = client.command("available_services")
        actual = [(entry["componentName"], entry["targetAction"]) for entry in services]
        assert actual == sorted(expected), role_name
        assert all(entry["id"] > 0 and entry["description"] for entry in services)
        visibility = client.command("client_service_visibility")
        for label, component, action in (
                ("Welcome", "WelcomeComponent", "GET_ALL_WELCOME_ENTRIES"),
                ("Messaging", "MessageBoardComponent", "GET_TOPICS"),
                ("Notifications", "NotificationComponent", "GET_NOTIFICATIONS_FOR_USER"),
                ("List All Users", "AdminComponent", "GET_ALL_USERS_WITH_STATUS"),
                ("Files", "FileComponent", "GET_FILE_ENTRIES"),
                ("Plug-ins", "PluginComponent", "GET_PLUGINS")):
            assert visibility["navigation"][label] == ((component, action) in expected), (role_name, label)
        assert visibility["navigation"]["Chat"] == {
            ("ChatComponent", "GET_CREATED_ROOMS"), ("ChatComponent", "GET_JOINED_ROOMS")
        }.issubset(expected)
        assert not visibility["navigation"]["Request Access"]
        for name, label, component, action in (
                ("new_room", "Chat", "ChatComponent", "START_ROOM"),
                ("new_topic", "Messaging", "MessageBoardComponent", "ADD_TOPIC"),
                ("compose_notification", "Notifications", "NotificationComponent", "CREATE_NOTIFICATION")):
            requirements = {(component, action)}
            if name == "compose_notification":
                requirements.add(("AdminComponent", "GET_ALL_USERS_WITH_STATUS"))
            assert visibility["controls"][name] == (
                visibility["navigation"][label] and requirements.issubset(expected)), (role_name, name)
        assert not visibility["outside_client_filtered"]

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
