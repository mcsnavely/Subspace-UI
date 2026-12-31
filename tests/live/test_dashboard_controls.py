# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import pytest
from PyQt6.QtGui import QImage

from tests.live.harness import LiveClient
from utils.color_scheme import dashboard_panel_color, load_color_scheme


@pytest.mark.parametrize("theme", ["aurora", "cyberpunk", "tokyo_night"])
def test_dashboard_panels_and_log_can_be_hidden_and_restored(live_cluster, theme):
    client = live_cluster.clients[0]
    client.command("dashboard_controls", expected_collapsed=[])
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
        restarted.command("dashboard_controls", expected_collapsed=["Notifications"])
        image = QImage(restarted.command("screenshot"))
        assert not image.isNull()
        assert image.pixelColor(4, 4) == load_color_scheme(theme)["window"]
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
            assert seen["panels"] == {
                name: dashboard_panel_color(colors["window"], name).name()
                for name in ("main_panel", "client_panel", "admin_panel")}
            assert seen["attention"] == colors["attention"].name()
    finally:
        restarted.close()


def test_network_viewer_inspects_and_exports_live_server_traffic(live_cluster):
    live_cluster.clients[0].command("network_messages")
