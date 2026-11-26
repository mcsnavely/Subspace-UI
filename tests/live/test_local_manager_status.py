import errno
import fcntl
import importlib
import json
import os
import pty
import select
import shutil
import signal
import socket
import struct
import subprocess
import termios
import time
from pathlib import Path

import pytest

from installer.server_properties import PROPERTY_DEFAULTS
from tests.live.harness import LiveClient, discover_server_jar, seed_database


@pytest.mark.parametrize("startup_succeeds", [True, False])
def test_local_manager_reports_managed_server_listener(request, tmp_path, startup_succeeds, monkeypatch):
    project = request.config.getoption("--live-server-project")
    if not project:
        raise pytest.UsageError("This test requires --live-server-project for the local manager script.")
    project = Path(project).expanduser().resolve()
    monkeypatch.syspath_prepend(str(project / "tools"))
    terminal_properties = importlib.import_module("server_properties")
    assert {spec.key: spec.default for spec in terminal_properties.PROPERTY_SPECS} == PROPERTY_DEFAULTS
    jar_option = request.config.getoption("--live-server-jar")
    jar = Path(jar_option).resolve() if jar_option else discover_server_jar(project)
    home = tmp_path / "server"
    home.mkdir()
    shutil.copyfile(jar, home / "server.jar")
    users = seed_database(jar, home / "subspace_db.sqlite", client_count=1)

    occupied = socket.socket()
    occupied.bind(("127.0.0.1", 0))
    port = occupied.getsockname()[1]
    if startup_succeeds:
        occupied.close()
    else:
        occupied.listen()
    (home / "installation.json").write_text(json.dumps({
        "spring": {
            "server.port": port,
            "email.smtp.host": "smtp.example.invalid" if startup_succeeds else "",
            "email.smtp.port": "587",
            "email.smtp.username": "manager-test@example.invalid",
            "email.smtp.password": "manager-test-password",
        },
    }))

    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 35, 160, 0, 0))
    environment = os.environ.copy()
    environment.update(HOME=str(tmp_path), TERM="xterm")
    manager = subprocess.Popen(
        ["bash", str(project / "tools" / "run_local_manager.sh"), "--home", str(home)],
        stdin=slave, stdout=slave, stderr=slave, env=environment,
    )
    os.close(slave)
    output = bytearray()
    observed = bytearray()

    def wait_for(text, timeout=90):
        deadline = time.monotonic() + timeout
        expected = text.encode()
        while expected not in output:
            if manager.poll() is not None:
                raise AssertionError(f"Manager exited: {output.decode(errors='replace')}")
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise AssertionError(f"Did not see {text!r}: {output.decode(errors='replace')}")
            if select.select([master], [], [], min(remaining, 0.5))[0]:
                chunk = os.read(master, 65536)
                output.extend(chunk)
                observed.extend(chunk)
        output.clear()

    try:
        wait_for("Runtime status : stopped")
        if startup_succeeds:
            os.write(master, b"e")
            changes = {
                "subspace.system.name": "Manager Live Test",
                "email.smtp.host": "smtp.example.invalid",
                "email.smtp.port": "587",
                "email.smtp.username": "updated@example.invalid",
                "email.smtp.password": "manager-live-secret",
            }
            for key in PROPERTY_DEFAULTS:
                wait_for(f"({key})")
                os.write(master, changes.get(key, "").encode() + b"\n")
            wait_for("Properties saved.")
            os.write(master, b" ")
            wait_for("Runtime status : stopped")
            properties = (home / "server.properties").read_text()
            assert "subspace.system.name=Manager Live Test" in properties
            assert "email.smtp.password=manager-live-secret" in properties
            assert b"manager-live-secret" not in observed
            assert (home / "server.properties").stat().st_mode & 0o777 == 0o600
        os.write(master, b"s")
        wait_for("Server process launched.")
        os.write(master, b" ")
        if startup_succeeds:
            wait_for("Runtime status : running")
            client = LiveClient({
                **users[0], "host": "127.0.0.1", "port": port, "use_encryption": True,
                "system_status_refresh_interval_seconds": 1, "color_scheme": "light",
                "message_poll_interval_seconds": 300,
                "plugin_path": str(tmp_path / "client" / "plugin-modules"),
            }, tmp_path / "client")
            try:
                assert client.ready()["connected"] is True
                (home / "server.jar").write_bytes(b"rebuilding jar")
                room_id = client.command("create_room", name="Room after rebuild")
                assert int(room_id) > 0
                assert "Topic after rebuild" in client.command(
                    "board_create_topic", name="Topic after rebuild")
            finally:
                client.close()
        else:
            deadline = time.monotonic() + 90
            log = home / "server.log"
            while time.monotonic() < deadline:
                if log.exists() and "Application run failed" in log.read_text(errors="replace"):
                    break
                time.sleep(0.1)
            else:
                pytest.fail("The server did not report its startup failure")
            wait_for("Runtime status : not listening")
            assert "Property 'email.smtp.host' is required" in log.read_text(errors="replace")
        os.write(master, b"t")
        wait_for("Local server stopped.", timeout=20)
        os.write(master, b" ")
        wait_for("Runtime status : stopped")
        assert not list((tmp_path / ".subspace_local_manager").glob("*.jar"))
        deadline = time.monotonic() + 10
        while manager.poll() is None and time.monotonic() < deadline:
            try:
                os.write(master, b"q")
                if select.select([master], [], [], 0.2)[0]:
                    os.read(master, 65536)
            except OSError as error:
                if error.errno != errno.EIO:
                    raise
                break
        manager.wait(timeout=2)
        assert manager.returncode == 0
    finally:
        occupied.close()
        if manager.poll() is None:
            pid_files = list((tmp_path / ".subspace_local_manager").glob("*.pid"))
            if pid_files:
                pid = int(pid_files[0].read_text().splitlines()[0])
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            manager.terminate()
            manager.wait(timeout=10)
        os.close(master)
