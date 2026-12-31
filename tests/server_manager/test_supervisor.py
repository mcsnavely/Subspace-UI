# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import os
import signal
import socket
import sys
import threading
import time
from unittest.mock import Mock

import pytest

from server_manager import supervisor
from server_manager.runtime import state_directory
from server_manager.supervisor import BoundedLogWriter, KeepAwake


class FakeSettings:
    def __init__(self, keep_awake=True):
        self.value = keep_awake

    def load(self):
        return self

    def keep_awake(self, _target):
        return self.value


class RecordingKeepAwake:
    instances = []

    def __init__(self, pid, log):
        self.pid = pid
        self.updates = []
        self.stopped = False
        RecordingKeepAwake.instances.append(self)

    def update(self, enabled):
        self.updates.append(enabled)

    def stop(self):
        self.stopped = True


def wait_for_listener(port, timeout=15):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                return True
        except OSError:
            time.sleep(0.05)
    return False


def stop_when_listening(port, signal_number=signal.SIGTERM):
    def stop():
        if wait_for_listener(port):
            os.kill(os.getpid(), signal_number)

    thread = threading.Thread(target=stop, daemon=True)
    thread.start()
    return thread


@pytest.fixture(autouse=True)
def recorded_keep_awake(monkeypatch):
    RecordingKeepAwake.instances = []
    monkeypatch.setattr(supervisor, "KeepAwake", RecordingKeepAwake)


def test_requested_stop_runs_snapshot_logs_and_cleans_up(target, runtime, port):
    state = state_directory(target)
    (state / supervisor.EXIT_STATUS_FILE).write_text("9")
    stopper = stop_when_listening(port)
    assert supervisor.run(target, lambda: FakeSettings(True), poll_seconds=0.05) == 0
    stopper.join(timeout=1)
    log = runtime.log_path.read_text()
    assert "Starting SubSpace" in log and "fake server listening -jar" in log
    assert str(state) in log.split("fake server listening -jar ")[1].splitlines()[0]
    assert "Stopping the server (SIGTERM)" in log and log.rstrip().endswith("Server stopped.")
    assert runtime.log_path.stat().st_mode & 0o777 == 0o600
    assert not runtime.pid_path.exists()
    assert not list(state.glob("server-*.jar"))
    assert (state / supervisor.EXIT_STATUS_FILE).read_text() == "0"
    assert not (state / supervisor.SUPERVISOR_PID_FILE).exists()
    keep_awake = RecordingKeepAwake.instances[0]
    assert keep_awake.updates and all(keep_awake.updates) and keep_awake.stopped


def test_unexpected_exit_reports_the_server_exit_code(target, runtime, port, monkeypatch):
    monkeypatch.setenv("FAKE_JAVA_EXIT", "3")
    assert supervisor.run(target, FakeSettings, poll_seconds=0.05) == 3
    assert (state_directory(target) / supervisor.EXIT_STATUS_FILE).read_text() == "3"
    assert "Server exited with code 3." in runtime.log_path.read_text()


def test_server_ignoring_stop_is_killed_after_the_timeout(target, runtime, port, monkeypatch):
    monkeypatch.setenv("FAKE_JAVA_IGNORE_TERM", "1")
    monkeypatch.setattr(supervisor, "STOP_TIMEOUT_SECONDS", 0.5)
    stopper = stop_when_listening(port, signal.SIGHUP)
    assert supervisor.run(target, FakeSettings, poll_seconds=0.05) == 0
    stopper.join(timeout=1)
    log = runtime.log_path.read_text()
    assert "Stopping the server (SIGHUP)" in log and "did not stop in time and was killed" in log


def test_server_hanging_after_a_failed_start_is_stopped_and_reported(target, runtime, port, monkeypatch):
    monkeypatch.setenv("FAKE_JAVA_HANG_AFTER_FAILURE", "1")
    assert supervisor.run(target, FakeSettings, poll_seconds=0.05) == 1
    log = runtime.log_path.read_text()
    assert "The server failed to start; stopping it." in log
    assert "fake server stopping" in log and log.rstrip().endswith("Server stopped after a failed start.")
    assert (state_directory(target) / supervisor.EXIT_STATUS_FILE).read_text() == "1"


def test_startup_failure_detector_finds_split_markers_once():
    detector = supervisor.StartupFailureDetector(b"run failed")
    detector.feed(b"Application run fa")
    assert not detector.detected.is_set()
    detector.feed(b"iled")
    assert detector.detected.is_set()
    detector.feed(b"more output")
    assert detector.detected.is_set()


def test_start_failure_is_logged_and_reported(target, runtime, port):
    (target.path / "server.jar").unlink()
    assert supervisor.run(target, FakeSettings) == 1
    assert "Unable to start the server: No installed server jar" in runtime.log_path.read_text()
    assert (state_directory(target) / supervisor.EXIT_STATUS_FILE).read_text() == "1"
    assert not (state_directory(target) / supervisor.SUPERVISOR_PID_FILE).exists()


def test_failure_before_log_and_after_snapshot_cleans_up(target, runtime, port, monkeypatch):
    monkeypatch.setattr(supervisor.subprocess, "Popen", Mock(side_effect=OSError("exec failed")))
    assert supervisor.run(target, FakeSettings) == 1
    assert not list(state_directory(target).glob("server-*.jar"))
    runtime.properties_path.write_text("logging.max-size-bytes=0\n")
    assert supervisor.run(target, FakeSettings) == 1


def test_bounded_log_keeps_the_newest_output(tmp_path):
    path = tmp_path / "server.log"
    path.write_bytes(b"0123456789")
    writer = BoundedLogWriter(path, 10)
    read, write = os.pipe()
    os.write(write, b"abcdefghij")
    os.close(write)
    writer.capture(os.fdopen(read, "rb")).join(timeout=2)
    assert path.read_bytes() == b"cdefghij"


def test_log_capture_errors_are_logged(tmp_path, caplog):
    writer = BoundedLogWriter(tmp_path / "server.log", 100)
    stream = Mock()
    stream.__enter__ = Mock(return_value=stream)
    stream.__exit__ = Mock(return_value=False)
    stream.read1.side_effect = OSError("closed")
    writer.capture(stream).join(timeout=2)
    assert "Unable to capture server output" in caplog.text


class FakeCaffeinate:
    def __init__(self, timeout=False):
        self.running = True
        self.timeout = timeout
        self.killed = False

    def poll(self):
        return None if self.running else 0

    def terminate(self):
        self.running = self.timeout

    def wait(self, timeout):
        if self.timeout:
            raise supervisor.subprocess.TimeoutExpired("caffeinate", timeout)

    def kill(self):
        self.killed = True


@pytest.fixture
def log():
    return Mock()


def test_keep_awake_holds_an_idle_assertion_tied_to_the_server(monkeypatch, log):
    process = FakeCaffeinate()
    popen = Mock(return_value=process)
    monkeypatch.setattr(supervisor.subprocess, "Popen", popen)
    keep = RealKeepAwake(4321, log, "darwin")
    keep.update(True)
    keep.update(True)
    assert popen.call_args.args[0] == ["caffeinate", "-i", "-w", "4321"]
    assert popen.call_count == 1 and keep.active
    keep.update(False)
    assert not keep.active
    assert "Mac may sleep normally" in log.line.call_args.args[0]


def test_keep_awake_kills_a_stuck_caffeinate_and_ignores_other_platforms(monkeypatch, log):
    stuck = FakeCaffeinate(timeout=True)
    monkeypatch.setattr(supervisor.subprocess, "Popen", Mock(return_value=stuck))
    keep = RealKeepAwake(1, log, "darwin")
    keep.update(True)
    keep.stop()
    assert stuck.killed and keep.process is None
    linux = RealKeepAwake(1, log, "linux")
    linux.update(True)
    assert not linux.active


def test_keep_awake_reports_missing_caffeinate_once(monkeypatch, log):
    popen = Mock(side_effect=OSError("missing"))
    monkeypatch.setattr(supervisor.subprocess, "Popen", popen)
    keep = RealKeepAwake(1, log, "darwin")
    keep.update(True)
    keep.update(True)
    assert popen.call_count == 1
    assert "Unable to keep the Mac awake: missing" in log.line.call_args.args[0]


RealKeepAwake = KeepAwake


@pytest.mark.skipif(sys.platform != "darwin", reason="caffeinate is macOS-only")
def test_real_caffeinate_follows_the_server_process(log):
    keep = RealKeepAwake(os.getpid(), log, "darwin")
    keep.update(True)
    try:
        assert keep.active
    finally:
        keep.stop()
    assert not keep.active
