# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

"""Foreground process that runs one SubSpace server for launchd (or a detached fallback)."""
import logging
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time

from server_manager.runtime import ServerRuntime, state_directory
from server_manager.settings import ManagerSettings
from utils.bounded_log import append_bounded_log


logger = logging.getLogger(__name__)
EXIT_STATUS_FILE = "last-exit"
SUPERVISOR_PID_FILE = "supervisor.pid"
STOP_TIMEOUT_SECONDS = 15
# Spring Boot logs this when the context fails, but non-daemon threads can keep the JVM alive afterwards.
STARTUP_FAILURE_MARKER = b"Application run failed"


class StartupFailureDetector:
    """Watches server output, including markers split across reads, for a failed Spring Boot startup."""

    def __init__(self, marker=STARTUP_FAILURE_MARKER):
        self.marker = marker
        self.detected = threading.Event()
        self._tail = b""

    def feed(self, chunk):
        if self.detected.is_set():
            return
        text = self._tail + chunk
        if self.marker in text:
            self.detected.set()
        self._tail = text[-(len(self.marker) - 1):]


class BoundedLogWriter:
    """Thread-safe writer that keeps the server log within its configured size."""

    def __init__(self, path, max_size_bytes):
        self.path = Path(path)
        self.max_size_bytes = max_size_bytes
        self._lock = threading.Lock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.touch(exist_ok=True)
        self.path.chmod(0o600)
        self.write(b"")

    def write(self, data):
        with self._lock, self.path.open("r+b") as log:
            append_bounded_log(log, data, self.max_size_bytes)

    def line(self, text):
        self.write(f"[SubSpace Server] {time.strftime('%Y-%m-%d %H:%M:%S')} {text}\n".encode("utf-8"))

    def capture(self, stream, observer=None):
        def copy():
            try:
                with stream:
                    while chunk := stream.read1(8192):
                        self.write(chunk)
                        if observer is not None:
                            observer(chunk)
            except (OSError, ValueError):
                logger.exception("Unable to capture server output in %s.", self.path)

        thread = threading.Thread(target=copy, name="subspace-server-log", daemon=True)
        thread.start()
        return thread


class KeepAwake:
    """Holds a macOS idle-sleep assertion with caffeinate for as long as the server process lives."""

    def __init__(self, pid, log, platform=sys.platform):
        self.pid = pid
        self.log = log
        self.supported = platform == "darwin"
        self.process = None

    @property
    def active(self):
        return self.process is not None and self.process.poll() is None

    def update(self, enabled):
        if enabled and self.supported and not self.active:
            try:
                self.process = subprocess.Popen(["caffeinate", "-i", "-w", str(self.pid)],
                                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError as error:
                self.supported = False
                self.log.line(f"Unable to keep the Mac awake: {error}")
                return
            self.log.line("Keeping the Mac awake while the server runs (idle sleep prevented).")
        elif not enabled and self.active:
            self.stop()
            self.log.line("The Mac may sleep normally while the server runs.")

    def stop(self):
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
        self.process = None


def _write_private(path, text):
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.chmod(0o600)
    temporary.replace(path)


def _remove_if_owned(path, text):
    try:
        if path.read_text(encoding="utf-8").strip() == text:
            path.unlink()
    except OSError:
        pass


def run(target, settings_factory=ManagerSettings, poll_seconds=1.0):
    """Run the server until it exits or a stop signal arrives; return the exit status for the service manager."""
    state = state_directory(target)
    (state / EXIT_STATUS_FILE).unlink(missing_ok=True)
    supervisor_pid = str(os.getpid())
    _write_private(state / SUPERVISOR_PID_FILE, supervisor_pid)
    runtime = None
    log = None
    snapshot = None
    try:
        runtime = ServerRuntime(target)
        log = BoundedLogWriter(runtime.log_path, runtime.max_log_size())
        snapshot = runtime.snapshot_jar(state)
        command = [runtime.java, "-jar", str(snapshot)]
        log.line(f"Starting {target.name} from {runtime.server_jar} on port {runtime.port()}.")
        logger.info("Starting %s with %s.", target.name, runtime.java)
        runtime.directory.mkdir(parents=True, exist_ok=True)
        runtime.database_path.parent.mkdir(parents=True, exist_ok=True)
        runtime.database_path.touch(exist_ok=True)
        process = subprocess.Popen(command, cwd=runtime.directory, env=runtime.environment(),
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    except Exception as error:
        logger.exception("Unable to start %s.", target.name)
        if log is not None:
            log.line(f"Unable to start the server: {error}")
        if snapshot is not None:
            snapshot.unlink(missing_ok=True)
        _write_private(state / EXIT_STATUS_FILE, "1")
        _remove_if_owned(state / SUPERVISOR_PID_FILE, supervisor_pid)
        return 1

    java_pid = str(process.pid)
    _write_private(runtime.pid_path, java_pid)
    startup = StartupFailureDetector()
    capture = log.capture(process.stdout, startup.feed)
    stop_requested = threading.Event()
    failed = False

    def request_stop(signum, _frame):
        if not stop_requested.is_set():
            stop_requested.set()
            log.line(f"Stopping the server ({signal.Signals(signum).name}).")
            if process.poll() is None:
                process.terminate()

    previous_handlers = {number: signal.signal(number, request_stop)
                         for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP)}
    awake = KeepAwake(process.pid, log)
    settings = settings_factory()
    try:
        while process.poll() is None:
            if startup.detected.is_set() and not stop_requested.is_set():
                failed = True
                stop_requested.set()
                log.line("The server failed to start; stopping it.")
                logger.error("%s failed to start; stopping the Java process.", target.name)
                process.terminate()
            if not stop_requested.is_set():
                awake.update(settings.load().keep_awake(target))
            try:
                process.wait(timeout=STOP_TIMEOUT_SECONDS if stop_requested.is_set() else poll_seconds)
            except subprocess.TimeoutExpired:
                if stop_requested.is_set():
                    log.line("The server did not stop in time and was killed.")
                    process.kill()
    finally:
        awake.stop()
        for number, handler in previous_handlers.items():
            signal.signal(number, handler)
        capture.join(timeout=5)
        _remove_if_owned(runtime.pid_path, java_pid)
        snapshot.unlink(missing_ok=True)
    if failed:
        code = 1
        log.line("Server stopped after a failed start.")
    else:
        code = 0 if stop_requested.is_set() else process.returncode
        log.line("Server stopped." if code == 0 else f"Server exited with code {process.returncode}.")
    logger.info("%s exited with %s.", target.name, process.returncode)
    _write_private(state / EXIT_STATUS_FILE, str(code))
    _remove_if_owned(state / SUPERVISOR_PID_FILE, supervisor_pid)
    return code
