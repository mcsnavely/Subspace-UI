# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

def test_all_requested_pages_shrink_without_clipping_or_page_scrolling(live_cluster):
    pages = live_cluster.clients[0].command("compact_pages")
    assert pages == ["System", "Role Authorization", "Properties", "Plug-ins",
                     "Users", "User Roles", "Files", "Welcome", "Messaging"]
