# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

def test_guest_connection_shows_only_welcome_and_request_access(live_cluster):
    result = live_cluster.clients[0].command(
        "guest_access_request",
        name="Guest Station",
        address=f"127.0.0.1:{live_cluster.server.port}",
        form=("Guest", "Visitor", "guest@example.com", "Please let me join movie night"))

    visible = {label for label, shown in result["navigation"].items() if shown}
    assert visible == {"Disconnect", "Welcome", "Request Access"}
    assert result["accepted"]
    assert result["restored"]
