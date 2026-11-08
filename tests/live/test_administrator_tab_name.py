def test_administrator_tab_uses_system_name_from_system_properties(live_cluster):
    client = live_cluster.clients[0]

    result = client.command("administrator_tab_label")

    assert result["tab_text"] == "Administrator: " + result["system_name"]
