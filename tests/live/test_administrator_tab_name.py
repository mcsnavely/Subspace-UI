# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

def test_administrator_tab_uses_system_name_from_system_properties(live_cluster):
    client = live_cluster.clients[0]

    result = client.command("administrator_tab_label")

    assert result["tab_text"] == "Administrator: " + result["system_name"]
