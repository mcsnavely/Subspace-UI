# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json
from unittest.mock import Mock

import pytest

from controller.admin_controller import AdminController
from controller.data_transfer_objects.user_role_model import RoleBuilder
from controller.services.properties_service import PropertiesService


def encode(value):
    return base64.b64encode(json.dumps(value).encode()).decode()


VALUES = {
    "properties": "plain-value",
    "plugins": encode({"version": "1", "key": "k", "description": "d"}),
    "roles": encode({"enabled": True}),
}


def group_response(group_name, group_ids):
    return json.dumps({"responseCode": "OK", "payload": encode({"properties": [
        {"id": index + 10, "name": f"item{index}", "groupId": group_id, "groupName": group_name,
         "value": VALUES[group_name]}
        for index, group_id in enumerate(group_ids)
    ]})})


def load(controller, group_name, group_ids):
    receive = {
        "properties": controller.received_properties_response,
        "plugins": controller.received_plugins_response,
        "roles": controller.received_roles_response,
    }[group_name]
    receive(group_response(group_name, group_ids))


DELETES = {"properties": "delete_property", "roles": "delete_role"}


def role():
    return RoleBuilder().with_id("21").with_name('Role "Quoted"').enabled(True).build()


SAVES = {
    ("properties", True): (lambda c: c.add_property('Name "Q"', 'va"lue'), "add_prop", 0, 'Name "Q"'),
    ("properties", False): (lambda c: c.update_property("31", 'Name "Q"', 'va"lue'), "chg_prop", 31, 'Name "Q"'),
    ("plugins", False): (lambda c: c.update_plugin("32", 'Plug "Q"', "1", "k", "d"), "chg_plugin_1", 32, 'Plug "Q"'),
    ("roles", True): (lambda c: c.add_role(role()), "add_role_1", 0, 'Role "Quoted"'),
    ("roles", False): (lambda c: c.update_role(role()), "update_role_1", 21, 'Role "Quoted"'),
}


def sent_message(network):
    message = json.loads(network.send_bytes.call_args.args[0])
    return message, json.loads(base64.b64decode(message["payload"]))


@pytest.mark.parametrize("group_name,create", list(SAVES), ids=[f"{g}-{'create' if c else 'edit'}" for g, c in SAVES])
@pytest.mark.parametrize("loaded,expected_group_id", [([3], 3), ([83], 83), ([], 0), ([3, 83], 0), ([0], 0)],
                         ids=["seeded", "legacy", "empty-by-name", "ambiguous-by-name", "invalid-by-name"])
def test_saves_use_loaded_group_id_or_fall_back_to_group_name(group_name, create, loaded, expected_group_id):
    network = Mock()
    controller = AdminController(PropertiesService(network))
    load(controller, group_name, loaded)
    save, request_id, prop_id, name = SAVES[(group_name, create)]

    save(controller)

    message, payload = sent_message(network)
    assert message["requestId"] == request_id
    assert message["targetAction"] == ("CREATE_NAMED_PROPERTIES" if create else "SET_PROPERTIES_BY_ID")
    assert (payload["groupId"], payload["groupName"]) == (expected_group_id, group_name)
    prop, = payload["properties"]
    assert (prop["id"], prop["name"], prop["groupId"], prop["groupName"]) == (
        prop_id, name, expected_group_id, group_name)
    if group_name == "properties":
        assert prop["value"] == 'va"lue'
    else:
        decoded = json.loads(base64.b64decode(prop["value"]))
        assert decoded["name" if group_name == "roles" else "key"] == ('Role "Quoted"' if group_name == "roles" else "k")


@pytest.mark.parametrize("group_name,request_id", [
    ("properties", "del_prop_1"), ("roles", "del_role_1")])
@pytest.mark.parametrize("group_id", [3, 83])
def test_deletes_use_loaded_group_id(group_name, request_id, group_id):
    network = Mock()
    controller = AdminController(PropertiesService(network))
    load(controller, group_name, [group_id])

    getattr(controller, DELETES[group_name])('Item "Q"')

    message, payload = sent_message(network)
    assert (message["requestId"], message["targetAction"]) == (request_id, "DELETE_NAMED_PROPERTIES")
    assert (payload["groupId"], payload["groupName"]) == (group_id, group_name)
    assert payload["properties"][0]["name"] == 'Item "Q"'


@pytest.mark.parametrize("group_name", list(DELETES))
@pytest.mark.parametrize("loaded", [None, [], [3, 83]], ids=["unloaded", "empty", "ambiguous"])
def test_deletes_without_loaded_group_send_nothing(group_name, loaded, caplog):
    network = Mock()
    controller = AdminController(PropertiesService(network))
    if loaded is not None:
        load(controller, group_name, [3])
        load(controller, group_name, loaded)

    getattr(controller, DELETES[group_name])("item")

    network.send_bytes.assert_not_called()
    assert f"Delete from {group_name} blocked" in caplog.text


@pytest.mark.parametrize("send", [
    lambda service: service.send_delete_property("x", 0),
    lambda service: service.send_delete_role("x", True),
])
def test_delete_service_requires_valid_group_id(send):
    network = Mock()
    with pytest.raises(ValueError, match="property-group ID"):
        send(PropertiesService(network))
    network.send_bytes.assert_not_called()
