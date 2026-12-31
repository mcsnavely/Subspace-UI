# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from dataclasses import dataclass
import enum
import logging
import os
from pathlib import Path
import plistlib
import re
import signal
import subprocess
import sys
import time

from server_manager.paths import MANAGER_HOME_VARIABLE, launch_agents_dir, manager_command
from server_manager.runtime import SERVICE_PATH, state_directory
from server_manager.supervisor import EXIT_STATUS_FILE, SUPERVISOR_PID_FILE


logger = logging.getLogger(__name__)
SERVER_LABEL_PREFIX = "app.mikoshi.subspace.server."
MANAGER_LABEL = "app.mikoshi.subspace.server-manager"
SUPERVISOR_LOG = "supervisor.log"
STOP_TIMEOUT_SECONDS = 25


class ServerState(enum.Enum):
    STOPPED = "Stopped"
    STARTING = "Starting"
    RUNNING = "Running"
    STOPPING = "Stopping"
    EXTERNAL = "Port in use"
    FAILED = "Stopped unexpectedly"


@dataclass(frozen=True)
class ServerStatus:
    state: ServerState
    port: int | None = None
    pid: int | None = None
    detail: str = ""

    @property
    def active(self):
        return self.state in (ServerState.STARTING, ServerState.RUNNING, ServerState.STOPPING)


def run_command(command, timeout=15):
    return subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=False)


def process_alive(pid):
    if not pid or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def read_pid(path):
    try:
        value = int(Path(path).read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None
    return value if value > 0 else None


def port_listeners(port, runner=run_command):
    """PIDs listening on the TCP port, or None when lsof is unavailable."""
    try:
        result = runner(["lsof", "-nP", "-t", f"-iTCP:{port}", "-sTCP:LISTEN"])
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode not in (0, 1):
        return None
    return {int(line) for line in result.stdout.split() if line.isdigit()}


def evaluate_status(runtime, service_pid, runner=run_command):
    """Combine the supervisor, Java PID and port owner so another program's listener is never reported as ours."""
    try:
        port = runtime.port()
    except ValueError as error:
        return ServerStatus(ServerState.FAILED, detail=str(error))
    listeners = port_listeners(port, runner)
    java_pid = read_pid(runtime.pid_path)
    if service_pid:
        if java_pid and process_alive(java_pid):
            if listeners is None or java_pid in listeners:
                return ServerStatus(ServerState.RUNNING, port, java_pid, f"Listening on port {port}")
            return ServerStatus(ServerState.STARTING, port, java_pid, "Waiting for the server to listen")
        return ServerStatus(ServerState.STARTING, port, None, "Launching Java")
    last_exit = read_pid(state_directory(runtime.target) / EXIT_STATUS_FILE)
    if listeners:
        return ServerStatus(ServerState.EXTERNAL, port, None,
                            f"Port {port} is used by another program (PID {', '.join(map(str, sorted(listeners)))})")
    if last_exit:
        return ServerStatus(ServerState.FAILED, port, None, f"Exited with code {last_exit}. See the server log.")
    return ServerStatus(ServerState.STOPPED, port, None, "")


def _write_plist(path, document):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("wb") as handle:
        plistlib.dump(document, handle)
    temporary.chmod(0o644)
    temporary.replace(path)


def _service_environment():
    environment = {"PATH": SERVICE_PATH}
    if os.environ.get(MANAGER_HOME_VARIABLE):
        environment[MANAGER_HOME_VARIABLE] = os.environ[MANAGER_HOME_VARIABLE]
    if os.environ.get("JAVA_HOME"):
        environment["JAVA_HOME"] = os.environ["JAVA_HOME"]
    return environment


class LaunchdService:
    """Runs a server's supervisor as a per-user launchd agent: survives the app quitting and ends at logout."""

    def __init__(self, target, runner=run_command, uid=None, command=None):
        self.target = target
        self.runner = runner
        self.command = command or manager_command()
        self.domain = f"gui/{os.getuid() if uid is None else uid}"
        self.label = SERVER_LABEL_PREFIX + target.key
        self.state = state_directory(target)

    @property
    def login_plist(self):
        return launch_agents_dir() / f"{self.label}.plist"

    @property
    def session_plist(self):
        return self.state / f"{self.label}.plist"

    @property
    def starts_at_login(self):
        return self.login_plist.is_file()

    def _document(self):
        log = str(self.state / SUPERVISOR_LOG)
        return {
            "Label": self.label,
            "ProgramArguments": [*self.command, "--run-server", self.target.kind, str(self.target.path)],
            "RunAtLoad": True,
            "LimitLoadToSessionType": "Aqua",
            "ProcessType": "Standard",
            "ExitTimeOut": STOP_TIMEOUT_SECONDS - 5,
            "WorkingDirectory": str(self.state),
            "StandardOutPath": log,
            "StandardErrorPath": log,
            "EnvironmentVariables": _service_environment(),
        }

    def _launchctl(self, *arguments):
        command = ["launchctl", *arguments]
        result = self.runner(command)
        logger.debug("%s exited with %s.", " ".join(command), result.returncode)
        return result

    def service_pid(self):
        """PID of the running supervisor, 0 when loaded but not running, or None when not loaded."""
        result = self._launchctl("print", f"{self.domain}/{self.label}")
        if result.returncode:
            return None
        match = re.search(r"^\tpid = (\d+)", result.stdout, re.MULTILINE)
        return int(match.group(1)) if match else 0

    def status(self, runtime):
        return evaluate_status(runtime, self.service_pid(), self.runner)

    def start(self):
        if self.service_pid():
            raise RuntimeError("The server is already running.")
        self._bootout()
        plist = self.login_plist if self.starts_at_login else self.session_plist
        _write_plist(plist, self._document())
        logger.info("Starting launchd service %s for %s.", self.label, self.target.name)
        result = self._launchctl("bootstrap", self.domain, str(plist))
        if result.returncode:
            detail = (result.stderr or result.stdout).strip()
            logger.error("launchctl bootstrap failed for %s: %s", self.label, detail)
            raise RuntimeError(f"macOS could not start the server: {detail or result.returncode}")

    def stop(self, timeout=STOP_TIMEOUT_SECONDS):
        pid = self.service_pid()
        if pid is None:
            logger.info("Launchd service %s is not loaded.", self.label)
            return
        logger.info("Stopping launchd service %s.", self.label)
        self._bootout()
        deadline = time.monotonic() + timeout
        while pid and process_alive(pid) and time.monotonic() < deadline:
            time.sleep(0.2)
        if pid and process_alive(pid):
            raise RuntimeError("The server did not stop in time.")
        logger.info("Stopped launchd service %s.", self.label)

    def _bootout(self):
        result = self._launchctl("bootout", f"{self.domain}/{self.label}")
        if result.returncode not in (0, 3, 113) and "No such process" not in result.stderr:
            logger.warning("launchctl bootout %s returned %s: %s", self.label, result.returncode, result.stderr.strip())

    def restart(self):
        self.stop()
        self.start()

    def set_start_at_login(self, enabled):
        if enabled:
            _write_plist(self.login_plist, self._document())
            self.session_plist.unlink(missing_ok=True)
            logger.info("The server %s will start at login.", self.target.name)
        else:
            if self.service_pid() is not None:
                _write_plist(self.session_plist, self._document())
            self.login_plist.unlink(missing_ok=True)
            logger.info("The server %s will no longer start at login.", self.target.name)

    def forget(self):
        """Stop the service and remove every launchd file for this server."""
        self.stop()
        self.login_plist.unlink(missing_ok=True)
        self.session_plist.unlink(missing_ok=True)


class ProcessService:
    """Fallback without a service manager: a detached supervisor that outlives the app until stopped."""

    starts_at_login = False

    def __init__(self, target, runner=run_command):
        self.target = target
        self.runner = runner
        self.state = state_directory(target)
        self.pid_path = self.state / SUPERVISOR_PID_FILE

    def service_pid(self):
        pid = read_pid(self.pid_path)
        return pid if pid and process_alive(pid) else None

    def status(self, runtime):
        return evaluate_status(runtime, self.service_pid(), self.runner)

    def start(self):
        if self.service_pid():
            raise RuntimeError("The server is already running.")
        logger.info("Starting a detached supervisor for %s.", self.target.name)
        with (self.state / SUPERVISOR_LOG).open("ab") as log:
            subprocess.Popen([*manager_command(), "--run-server", self.target.kind, str(self.target.path)],
                             cwd=self.state, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                             start_new_session=True, env={**os.environ, **_service_environment(),
                                                          "PATH": os.environ.get("PATH", SERVICE_PATH)})

    def stop(self, timeout=STOP_TIMEOUT_SECONDS):
        pid = self.service_pid()
        if pid is None:
            return
        logger.info("Stopping supervisor %s for %s.", pid, self.target.name)
        os.kill(pid, signal.SIGTERM)
        deadline = time.monotonic() + timeout
        while process_alive(pid) and time.monotonic() < deadline:
            time.sleep(0.2)
        if process_alive(pid):
            raise RuntimeError("The server did not stop in time.")

    def restart(self):
        self.stop()
        self.start()

    def set_start_at_login(self, enabled):
        if enabled:
            raise RuntimeError("Starting the server at login is only supported on macOS.")

    def forget(self):
        self.stop()


def service_for(target, runner=run_command, platform=sys.platform):
    return LaunchdService(target, runner) if platform == "darwin" else ProcessService(target, runner)


class LoginItem:
    """Per-user launch agent that opens the menu-bar app at login."""

    def __init__(self, command=None):
        self.command = command or manager_command()
        self.path = launch_agents_dir() / f"{MANAGER_LABEL}.plist"

    @property
    def enabled(self):
        return self.path.is_file()

    def set_enabled(self, enabled):
        if enabled:
            _write_plist(self.path, {
                "Label": MANAGER_LABEL,
                "ProgramArguments": self.command,
                "RunAtLoad": True,
                "LimitLoadToSessionType": "Aqua",
                "ProcessType": "Interactive",
                "EnvironmentVariables": _service_environment(),
            })
            logger.info("SubSpace Server will open at login.")
        else:
            self.path.unlink(missing_ok=True)
            logger.info("SubSpace Server will no longer open at login.")
