from tests.live.harness import LiveClient


def test_dashboard_panels_and_log_can_be_hidden_and_restored(live_cluster):
    client = live_cluster.clients[0]
    client.command("dashboard_controls", expected_collapsed=[])
    client.command("shutdown")
    client.process.join(timeout=10)
    assert not client.process.is_alive()
    live_cluster.clients[1].command(
        "status", expected={"connectedUsers": 2, "loggedInUsers": 2, "notLoggedInUsers": 0})

    config = {
        **live_cluster.users[0], "host": "127.0.0.1", "port": live_cluster.server.port,
        "use_encryption": live_cluster.server.encrypted, "color_scheme": "light",
        "system_status_refresh_interval_seconds": 1,
        "plugin_path": str(client.directory / "plugin-modules"),
    }
    restarted = LiveClient(config, client.directory)
    try:
        assert restarted.ready()["connected"]
        restarted.command("dashboard_controls", expected_collapsed=["Notifications"])
    finally:
        restarted.close()


def test_network_viewer_inspects_and_exports_live_server_traffic(live_cluster):
    live_cluster.clients[0].command("network_messages")
