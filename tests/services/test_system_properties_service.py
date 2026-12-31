# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json
from unittest.mock import Mock

import pytest

from controller.data_transfer_objects.system_properties import SystemPropertiesBuilder
from controller.services.properties_service import PropertiesService


@pytest.mark.parametrize("old_value", [None, "", " ", "image"])
@pytest.mark.parametrize("new_value", [None, "", "replacement"])
def test_system_image_values_are_serialized_as_json_null_or_strings(old_value, new_value):
    old = (SystemPropertiesBuilder().with_group_id(82)
           .with_system_banner(5, old_value).with_owner_avatar(15, old_value).build())
    new = SystemPropertiesBuilder().with_system_banner(5, new_value).with_owner_avatar(15, new_value).build()
    network = Mock()
    service = PropertiesService(network)
    changed = service.send_update_system_info(old, new)
    expected_changed = (old_value.strip() if old_value is not None else None) != new_value
    assert changed == expected_changed
    if not changed:
        network.send_bytes.assert_not_called()
        return
    message = json.loads(network.send_bytes.call_args.args[0])
    payload = json.loads(base64.b64decode(message["payload"]))
    assert payload["groupId"] == 82
    assert payload["groupName"] == "system"
    properties = payload["properties"]
    assert all(prop["groupId"] == 82 and prop["groupName"] == "system" for prop in properties)
    assert {prop["name"]: (prop["id"], prop["value"]) for prop in properties} == {
        "SystemBanner": (5, new_value), "OwnerAvatar": (15, new_value),
    }


def test_system_property_changes_require_a_loaded_group():
    old = SystemPropertiesBuilder().with_system_name(-1, "").build()
    new = SystemPropertiesBuilder().with_system_name(-1, "Unsaved name").build()
    network = Mock()
    with pytest.raises(ValueError, match="System properties have not loaded"):
        PropertiesService(network).send_update_system_info(old, new)
    network.send_bytes.assert_not_called()
