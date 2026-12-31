# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

def test_live_dashboard_buttons_wrap_and_rejoin_without_stretching(live_cluster):
    compact, wide, compact_again = live_cluster.clients[0].command("responsive_buttons")
    assert compact == compact_again
    compact_rows = {tuple(group["labels"]): group["rows"] for group in compact}
    wide_rows = {tuple(group["labels"]): group["rows"] for group in wide}
    assert compact_rows.keys() == wide_rows.keys()
    assert all(wide_rows[labels] <= rows for labels, rows in compact_rows.items())
    assert any(wide_rows[labels] < rows for labels, rows in compact_rows.items())
