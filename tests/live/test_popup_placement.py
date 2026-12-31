# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

def center(rect):
    x, y, width, height = rect
    return x + width / 2, y + height / 2


def test_popups_open_centered_on_the_dashboard_wherever_it_is(live_cluster):
    # The 1100x720 dashboard is wider than the 800x800 offscreen screen; these spots keep its center far
    # enough inside the screen that the popup fits without being clamped to the screen edge. Both keep the
    # top at 0 so the dashboard never hangs off the bottom, which the offscreen platform answers by growing it.
    placements = live_cluster.clients[0].command(
        "popup_placement", dashboard_offsets=[(-200, 0), (-300, 0)])

    for placement in placements:
        dashboard_x, dashboard_y = center(placement["dashboard"])
        popup_x, popup_y = center(placement["popup"])
        assert abs(popup_x - dashboard_x) <= 1 and abs(popup_y - dashboard_y) <= 1, placement
    assert placements[0]["popup"][:2] != placements[1]["popup"][:2]
    assert placements[0]["client"][:2] == placements[1]["client"][:2]
