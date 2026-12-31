# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from pathlib import Path
import json
import shutil
import socket
import subprocess
import time

import pytest

from installer.core import child_environment
from tests.live.harness import LiveClient, discover_server_jar, seed_database, stop_process


@pytest.mark.parametrize("mode", ["installed-jar", "explicit-home"])
def test_server_uses_runtime_database_from_unrelated_working_directory(request, tmp_path, mode):
    jar_option = request.config.getoption("--live-server-jar")
    project_option = request.config.getoption("--live-server-project")
    if not jar_option and not project_option:
        raise pytest.UsageError("--live requires --live-server-project or --live-server-jar")
    jar = Path(jar_option) if jar_option else discover_server_jar(Path(project_option))
    home = tmp_path / "server home"
    home.mkdir()
    users = seed_database(jar, home / "subspace_db.sqlite", client_count=1)
    unrelated = tmp_path / "unrelated cwd"
    unrelated.mkdir()
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    email_properties = {
        "email.smtp.host": "smtp.example.invalid",
        "email.smtp.port": "587",
        "email.smtp.username": "runtime-home-test@example.invalid",
        "email.smtp.password": "runtime-home-test-password",
    }
    command = ["java", "-jar"]
    if mode == "installed-jar":
        shutil.copyfile(jar, home / "server.jar")
        (home / "installation.json").write_text(json.dumps({
            "spring": {
                "server.port": port, "spring.datasource.url": "jdbc:sqlite:subspace_db.sqlite",
                **email_properties,
            }}))
        command.append(str(home / "server.jar"))
    else:
        # CLI configuration must not be mistaken for a database-command exit.
        command.extend([str(jar), f"--subspace.home={home}", f"--server.port={port}"])
    process = None
    client = None
    with (tmp_path / "server.log").open("w") as log:
        try:
            environment = child_environment()
            environment.pop("SUBSPACE_HOME", None)
            environment["SPRING_APPLICATION_JSON"] = json.dumps(email_properties)
            process = subprocess.Popen(command, cwd=unrelated, env=environment,
                                       stdout=log, stderr=subprocess.STDOUT)
            deadline = time.monotonic() + 60
            while True:
                if process.poll() is not None:
                    raise RuntimeError(f"Server exited: {process.returncode}; see {tmp_path / 'server.log'}")
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                        break
                except (ConnectionRefusedError, TimeoutError):
                    if time.monotonic() > deadline:
                        raise TimeoutError("Server did not become ready.")
                    time.sleep(0.1)
            client = LiveClient({
                **users[0], "host": "127.0.0.1", "port": port, "use_encryption": True,
                "system_status_refresh_interval_seconds": 1,
                "plugin_path": str(tmp_path / "client-plugins"),
            }, tmp_path / "client", False)
            assert client.ready()["connected"]
            result = client.command("system_statistics", expected={
                "totalUsers": 1, "totalMessages": 0, "totalChatRooms": 0})
            assert Path(result["statistics"]["databasePath"]).resolve() == home / "subspace_db.sqlite"
            assert not (unrelated / "subspace_db.sqlite").exists()
            assert (home / "plugins").is_dir()
        finally:
            if client is not None:
                client.close()
            if process is not None:
                stop_process(process)
