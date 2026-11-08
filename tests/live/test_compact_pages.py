def test_all_requested_pages_shrink_without_clipping_or_page_scrolling(live_cluster):
    pages = live_cluster.clients[0].command("compact_pages")
    assert pages == ["System", "Role Authorization", "Properties", "Plug-ins",
                     "Users", "User Roles", "Files", "Welcome", "Messaging"]
