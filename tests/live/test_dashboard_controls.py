import pytest
from PyQt5.QtGui import QImage

from tests.live.harness import LiveClient
from utils.color_scheme import load_color_scheme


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


def test_network_viewer_inspects_and_exports_live_server_traffic(live_cluster):
    live_cluster.clients[0].command("network_messages")
