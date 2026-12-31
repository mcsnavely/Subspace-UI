# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import pytest

from tests.live.harness import LiveClient, server_build_version
from utils.version import UI_VERSION, is_compatible, parse_version


def launch(cluster, user, name, ui_version):
    config = {
        **user, "host": "127.0.0.1", "port": cluster.server.port,
        "use_encryption": cluster.server.encrypted,
        "system_status_refresh_interval_seconds": 1, "color_scheme": "light",
        "message_poll_interval_seconds": 300}
    return LiveClient(config, cluster.directory / name, visible=False, ui_version=ui_version)


def test_status_panel_shows_server_build_version(live_cluster, live_server_jar):
    build_version = server_build_version(live_server_jar)
    assert is_compatible(parse_version(UI_VERSION), parse_version(build_version))

    for client in live_cluster.clients:
        assert client.command("server_version", expected=build_version) == {
            "rendered": build_version, "session": build_version, "is_label": True}
    live_cluster.clients[0].command("screenshot")


def server_log(cluster):
    return (cluster.directory / "server.log").read_text(encoding="utf-8", errors="replace")


def test_incompatible_ui_version_is_refused_before_logon(live_cluster, live_server_jar):
    build_version = server_build_version(live_server_jar)
    server = parse_version(build_version)
    incompatible = "{0}.{1}.{2}".format(server.major, server.minor + 1, server.patch)
    logons_before = server_log(live_cluster).count("Logon request received")
    client = launch(live_cluster, live_cluster.users[0], "client-incompatible", incompatible)
    try:
        with pytest.raises(RuntimeError, match="Incompatible server version") as failure:
            client.ready()
        assert "the server is version {0} but this UI is version {1}".format(
            build_version, incompatible) in str(failure.value)
        assert "major and minor numbers must match" in str(failure.value)
    finally:
        client.close()

    log = server_log(live_cluster)
    assert "Server version {0} sent to".format(build_version) in log
    assert log.count("Logon request received") == logons_before
    # The refused client never logged on, so the existing sessions are unaffected.
    assert live_cluster.clients[0].command("server_version", expected=build_version)["rendered"] == build_version
