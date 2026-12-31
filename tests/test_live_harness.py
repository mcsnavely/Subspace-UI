# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from unittest.mock import Mock
import zipfile

import pytest

from controller.data_transfer_objects.user_model import UserBuilder
from tests.live.harness import LiveServer, discover_server_jar, seed_database, stop_process


def test_complete_suite_accepts_live_options_before_collecting_nested_tests(tmp_path):
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/", "--live",
         "--live-server-project", str(tmp_path), "--collect-only", "-q"],
        cwd=Path(__file__).resolve().parents[1],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=60)
    assert result.returncode == 0, result.stdout
    assert "tests collected" in result.stdout


@pytest.fixture
def seed_jar(tmp_path):
    jar = tmp_path / "server.jar"
    role = base64.b64encode(json.dumps({"superAdmin": True}).encode()).decode()
    with zipfile.ZipFile(jar, "w") as archive:
        archive.writestr("BOOT-INF/classes/script/init_db_create.sql",
                         "CREATE TABLE PropertyGroup (id INTEGER PRIMARY KEY, name TEXT);"
                         "CREATE TABLE Property (id INTEGER PRIMARY KEY, groupId INTEGER, "
                         "name TEXT, value TEXT);")
        archive.writestr("BOOT-INF/classes/script/init_db_load.sql",
                         "INSERT INTO PropertyGroup VALUES (1, 'users'), (2, 'roles');"
                         f"INSERT INTO Property VALUES (1, 2, 'Admin role', '{role}');"
                         "INSERT INTO Property VALUES (2, 1, 'Bundled user', '{}');")
    return jar


def test_seed_creates_distinct_users_with_server_compatible_passwords(seed_jar, tmp_path):
    database = tmp_path / "isolated.sqlite"
    users = seed_database(seed_jar, database)
    assert len(users) == 3
    assert len({user["user_id"] for user in users}) == 3
    assert len({user["password"] for user in users}) == 3
    with sqlite3.connect(database) as connection:
        rows = connection.execute(
            "SELECT p.id, p.name, p.value FROM Property p JOIN PropertyGroup g ON g.id = p.groupId "
            "WHERE g.name = 'users' ORDER BY p.id").fetchall()
    assert len(rows) == 3
    for row, user in zip(rows, users):
        user_id, name, encoded = row
        payload = json.loads(base64.b64decode(encoded))
        assert str(user_id) == user["user_id"]
        assert name.startswith("Live.")
        assert payload["passwordHash"] == UserBuilder.hash_password(user["password"])
        assert payload["assignedRoleIds"] == ["1"]
        assert payload["banned"] is False


def test_seed_refuses_existing_database_without_modifying_it(seed_jar, tmp_path):
    database = tmp_path / "existing.sqlite"
    database.write_bytes(b"existing data must never be modified")
    with pytest.raises(FileExistsError, match="Refusing"):
        seed_database(seed_jar, database)
    assert database.read_bytes() == b"existing data must never be modified"


def test_discovery_excludes_plain_jar(tmp_path):
    directory = tmp_path / "build" / "libs"
    directory.mkdir(parents=True)
    executable = directory / "server.jar"
    executable.touch()
    (directory / "server-plain.jar").touch()
    assert discover_server_jar(tmp_path) == executable


def test_missing_jar_has_build_instructions(tmp_path):
    with pytest.raises(FileNotFoundError, match="bootJar"):
        discover_server_jar(tmp_path)


def test_stop_process_terminates_and_reaps():
    process = Mock()
    process.poll.return_value = None
    stop_process(process)
    process.terminate.assert_called_once()
    process.wait.assert_called_once_with(timeout=10)
    process.kill.assert_not_called()


def test_stop_process_kills_and_reaps_after_timeout():
    process = Mock()
    process.poll.return_value = None
    process.wait.side_effect = [subprocess.TimeoutExpired("server", 10), 0]
    stop_process(process)
    process.terminate.assert_called_once()
    process.kill.assert_called_once()
    assert process.wait.call_count == 2


def test_failed_server_launch_closes_log(tmp_path, monkeypatch):
    monkeypatch.setattr(subprocess, "Popen", Mock(side_effect=FileNotFoundError("java")))
    server = LiveServer(tmp_path / "server.jar", tmp_path)
    with pytest.raises(FileNotFoundError, match="java"):
        server.start()
    assert server.log.closed
    assert server.process is None
