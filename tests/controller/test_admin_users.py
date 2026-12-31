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
from controller.data_transfer_objects.user_model import UserBuilder
from controller.services.properties_service import PropertiesService


def users_response(group_ids):
    return json.dumps({
        "responseCode": "OK",
        "payload": base64.b64encode(json.dumps({
            "properties": [
                {"id": index + 10, "groupId": group_id,
                 "value": base64.b64encode(json.dumps({
                     "firstName": "Existing", "lastName": str(index),
                 }).encode()).decode()}
                for index, group_id in enumerate(group_ids)
            ],
        }).encode()).decode(),
    })


@pytest.mark.parametrize("create", [True, False], ids=["create", "edit"])
@pytest.mark.parametrize("group_id", [4, 84])
def test_user_saves_use_loaded_group_and_escape_names(create, group_id):
    network = Mock()
    controller = AdminController(PropertiesService(network))
    controller.received_users_response(users_response([group_id]))
    user = (UserBuilder().with_id("41").with_first_name('New "User"')
            .with_last_name("Test\\Name").with_password("stored-hash")
            .with_role_ids(["9"]).build())
    save = controller.add_user if create else controller.update_user
    save(user)

    message = json.loads(network.send_bytes.call_args.args[0])
    assert message["requestId"] == ("add_user_1" if create else "update_user_1")
    assert message["targetAction"] == ("CREATE_NAMED_PROPERTIES" if create else "SET_PROPERTIES_BY_ID")
    payload = json.loads(base64.b64decode(message["payload"]))
    assert payload["groupId"] == group_id
    assert payload["groupName"] == "users"
    prop, = payload["properties"]
    assert prop["groupId"] == group_id
    assert prop["groupName"] == "users"
    assert prop["id"] == (0 if create else 41)
    assert prop["name"] == 'New "User".Test\\Name'
    assert json.loads(base64.b64decode(prop["value"])) == user.__dict__


@pytest.mark.parametrize("create", [True, False], ids=["create", "edit"])
@pytest.mark.parametrize("group_ids", [None, [], [0], [-1], [True], ["84"], [4, 84]])
def test_user_saves_without_valid_loaded_group_report_error_and_send_nothing(create, group_ids):
    network = Mock()
    controller = AdminController(PropertiesService(network))
    if group_ids is not None:
        controller.received_users_response(users_response([84]))
        controller.received_users_response(users_response(group_ids))
    completed = Mock()
    controller.user_save_completed.connect(completed)
    user = UserBuilder().with_id("41").build()
    save = controller.add_user if create else controller.update_user
    save(user)
    network.send_bytes.assert_not_called()
    success, error = completed.call_args.args
    assert not success
    assert "Reconnect" in error


@pytest.mark.parametrize("group_id", [0, -1, None, "84", True])
def test_user_service_rejects_invalid_groups(group_id):
    network = Mock()
    with pytest.raises(ValueError, match="property-group ID"):
        PropertiesService(network).send_add_user(UserBuilder().build(), group_id)
    network.send_bytes.assert_not_called()


@pytest.mark.parametrize("success", [True, False], ids=["confirmed", "rejected"])
def test_user_save_confirmation_reports_result_and_only_refreshes_after_success(success):
    network = Mock()
    controller = AdminController(PropertiesService(network))
    completed = Mock()
    controller.user_save_completed.connect(completed)
    error = "" if success else "Group 84 not found"
    controller.get_users_when_updated(json.dumps({
        "responseCode": "OK" if success else "BAD_REQUEST",
        "errorMessage": error,
    }))
    completed.assert_called_once_with(success, error)
    if success:
        message = json.loads(network.send_bytes.call_args.args[0])
        assert message["targetAction"] == "GET_GROUP_PROPERTIES"
        assert json.loads(base64.b64decode(message["payload"]))["groupName"] == "users"
    else:
        network.send_bytes.assert_not_called()
