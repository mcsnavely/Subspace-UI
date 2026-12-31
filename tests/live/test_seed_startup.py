# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
from contextlib import ExitStack
import json
import sqlite3
import subprocess
import zipfile

import pytest

from installer.core import child_environment
from tests.live.harness import LiveClient, LiveServer


@pytest.mark.parametrize("encrypted", [True, False], ids=["encrypted", "plaintext"])
def test_server_starts_with_complete_seed_and_seeded_admin_can_log_in(
        live_server_jar, tmp_path, request, encrypted):
    database = tmp_path / "subspace_db.sqlite"
    environment = child_environment()
    environment["SPRING_APPLICATION_JSON"] = json.dumps({
        "subspace.home": str(tmp_path),
        "spring.datasource.url": f"jdbc:sqlite:{database}",
        "email.smtp.host": "smtp.example.invalid",
        "email.smtp.port": "587",
        "email.smtp.username": "live-test@example.invalid",
        "email.smtp.password": "live-test-password",
    })
    print(f"\nUnmodified-seed startup logs, database, and UI screenshots: {tmp_path}", flush=True)
    with (tmp_path / "database-setup.log").open("w", encoding="utf-8") as log:
        subprocess.run(
            ["java", "-jar", str(live_server_jar), "--create-db", "--load-db"],
            cwd=tmp_path, env=environment, stdout=log, stderr=subprocess.STDOUT,
            check=True, timeout=90)

    with zipfile.ZipFile(live_server_jar) as archive, sqlite3.connect(":memory:") as expected, \
            sqlite3.connect(database) as actual:
        for script in ("create", "load"):
            expected.executescript(
                archive.read(f"BOOT-INF/classes/script/init_db_{script}.sql").decode("utf-8"))
        tables = expected.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()
        for (table,) in tables:
            query = f'SELECT * FROM "{table}" ORDER BY rowid'
            assert actual.execute(query).fetchall() == expected.execute(query).fetchall(), table
        admin_id, encoded = actual.execute(
            "SELECT p.id, p.value FROM Property p JOIN PropertyGroup g ON p.groupId=g.id"
            " WHERE g.name='users' AND p.name='AdminGUI.User'").fetchone()
        admin = json.loads(base64.b64decode(encoded))

    server = LiveServer(live_server_jar, tmp_path, encrypted)
    with ExitStack() as cleanup:
        cleanup.callback(server.close)
        server.start()
        assert server.process.poll() is None

        client = LiveClient({
            "user_id": str(admin_id),
            "user_name": f'{admin["firstName"]} {admin["lastName"]}',
            "password": "letmein",
            "host": "127.0.0.1", "port": server.port, "use_encryption": encrypted,
            "system_status_refresh_interval_seconds": 1, "color_scheme": "light",
            "plugin_path": str(tmp_path / "client-plugins"),
        }, tmp_path / "client", request.config.getoption("--live-visible"))
        cleanup.callback(client.close)
        ready = client.ready()
        assert ready["connected"] is True
        assert ready["user_id"] == str(admin_id)

        result = client.command("system_statistics", expected={
            "totalUsers": 1, "totalMessages": 0, "totalChatRooms": 0})
        assert result["statistics"]["databasePath"] == str(database)
        assert client.command("compact_database")["success"] is True
        client.command("screenshot")

    assert not client.process.is_alive()
    assert server.process.poll() is not None
