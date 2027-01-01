# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import pytest
from PyQt6.QtGui import QImage

from tests.live.harness import LiveClient
from utils.color_scheme import load_color_scheme


@pytest.mark.parametrize("theme", ["aurora", "cyberpunk", "tokyo_night"])
def test_unified_window_status_popover_and_ribbon(live_cluster, theme):
    client = live_cluster.clients[0]
    client.command("unified_window")
    stats = client.command("minimize_to_ribbon")
    assert int(stats["connectedUsers"].split()[-1]) >= 1
    client.command("shutdown")
    client.process.join(timeout=10)
    assert not client.process.is_alive()
    live_cluster.clients[1].command(
        "status", expected={"connectedUsers": 2, "loggedInUsers": 2, "notLoggedInUsers": 0})

    config = {
        **live_cluster.users[0], "host": "127.0.0.1", "port": live_cluster.server.port,
        "use_encryption": live_cluster.server.encrypted, "color_scheme": theme,
        "system_status_refresh_interval_seconds": 1,
        "plugin_path": str(client.directory / "plugin-modules"),
    }
    restarted = LiveClient(config, client.directory)
    try:
        assert restarted.ready()["connected"]
        restarted.command("unified_window")
        image = QImage(restarted.command("screenshot"))
        assert not image.isNull()
    finally:
        restarted.close()


def test_system_theme_uses_the_native_look_and_follows_os_light_and_dark(live_cluster):
    client = live_cluster.clients[0]
    client.command("shutdown")
    client.process.join(timeout=10)
    assert not client.process.is_alive()

    config = {
        **live_cluster.users[0], "host": "127.0.0.1", "port": live_cluster.server.port,
        "use_encryption": live_cluster.server.encrypted, "color_scheme": "system",
        "system_status_refresh_interval_seconds": 1,
        "plugin_path": str(client.directory / "plugin-modules"),
    }
    restarted = LiveClient(config, client.directory)
    try:
        assert restarted.ready()["connected"]
        result = restarted.command("os_appearance", appearances=["light", "dark"])
        assert result["style"] == result["native_style"]
        assert result["style_sheet"] == ""
        assert result["window"] not in {load_color_scheme(theme)["window"].name() for theme in ("light", "dark")}
        for appearance, seen in result["appearances"].items():
            colors = load_color_scheme(appearance)
            assert seen["window"] == colors["window"].name()
            assert seen["attention"] == colors["attention"].name()
    finally:
        restarted.close()


def test_network_viewer_inspects_and_exports_live_server_traffic(live_cluster):
    live_cluster.clients[0].command("network_messages")


def test_user_sets_and_removes_own_avatar_visible_to_peers(live_cluster):
    owner, peer = live_cluster.clients[0], live_cluster.clients[1]
    owner_id = live_cluster.users[0]["user_id"]
    assert owner.command("avatar", operation="read", user_id=owner_id, expected=False)["avatar"] is None
    assert owner.command("avatar", operation="set", color="#cc3300") == "Avatar saved."
    stored = peer.command("avatar", operation="read", user_id=owner_id, expected=True)["avatar"]
    image = QImage.fromData(__import__("base64").b64decode(stored))
    assert not image.isNull() and image.pixelColor(10, 10).name() == "#cc3300"
    assert owner.command("avatar", operation="remove") == "Avatar saved."
    assert peer.command("avatar", operation="read", user_id=owner_id, expected=False)["avatar"] is None
