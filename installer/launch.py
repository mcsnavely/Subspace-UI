import json
import logging
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import threading
import time

from installer.core import child_environment
from installer.server_properties import REQUIRED_PROPERTY_VALUES, default_server_properties
from utils.bounded_log import DEFAULT_LOG_SIZE_BYTES, append_bounded_log


logger = logging.getLogger(__name__)


def _capture_process_log(process, log_path, max_size_bytes):
    def capture():
        try:
            with process.stdout, log_path.open("r+b") as log:
                append_bounded_log(log, b"", max_size_bytes)
                while True:
                    chunk = process.stdout.read1(8192)
                    if not chunk:
                        break
                    append_bounded_log(log, chunk, max_size_bytes)
        except OSError:
            logger.exception("Unable to capture installed server output in %s.", log_path)

    thread = threading.Thread(target=capture, name="subspace-server-log", daemon=True)
    thread.start()
    return thread


def _read_server_properties(directory, spring):
    path = directory / "server.properties"
    values = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip()
    defaults = default_server_properties(directory)
    return {key: values.get(key, str(spring.get(key, default)).lower()
                             if isinstance(spring.get(key, default), bool)
                             else str(spring.get(key, default)))
            for key, default in defaults.items()}


def server_environment(directory, installation):
    spring = dict(installation["spring"])
    spring.update(_read_server_properties(directory, spring))
    for key, required in REQUIRED_PROPERTY_VALUES.items():
        if str(spring.get(key)).lower() != required:
            logger.warning("Overriding %s=%s with required value %s.", key, spring.get(key), required)
            spring[key] = required
    spring.setdefault("plugins.directory", str(directory / "plugins"))
    spring.setdefault("plugins.data-directory", str(directory / "plugins-data"))
    environment = child_environment()
    environment["SUBSPACE_HOME"] = str(directory)
    environment["SPRING_APPLICATION_JSON"] = json.dumps(spring)
    return environment


def _server_pid_path(directory):
    return directory / "server.pid"


def _command_is_server(directory, pid):
    result = subprocess.run(["ps", "-p", str(pid), "-o", "args="],
                            capture_output=True, text=True, timeout=5, check=False)
    if result.returncode:
        return False
    jar = str((directory / "server.jar").resolve())
    return re.search(r"(?:^|\s)-jar\s+" + re.escape(jar) + r"(?:\s|$)",
                     result.stdout.strip()) is not None


def server_status(directory):
    directory = Path(directory).expanduser().resolve()
    settings = json.loads((directory / "installation.json").read_text(encoding="utf-8"))
    spring = settings["spring"]
    port = int(_read_server_properties(directory, spring)["server.port"])
    pid_path = _server_pid_path(directory)
    if pid_path.exists():
        try:
            pid = int(pid_path.read_text(encoding="utf-8").strip())
        except ValueError:
            pid = 0
        if pid > 0 and _command_is_server(directory, pid):
            return "running", pid, True
        pid_path.unlink(missing_ok=True)
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.2):
            return "running", None, False
    except (ConnectionRefusedError, TimeoutError, OSError):
        return "stopped", None, False


def stop_server(directory, timeout=8):
    directory = Path(directory).expanduser().resolve()
    status, pid, managed = server_status(directory)
    if status != "running":
        raise RuntimeError("The installed server is not running.")
    if not managed:
        raise RuntimeError("The server is running but was not started by this launcher.")
    pid_path = _server_pid_path(directory)
    os.kill(pid, signal.SIGTERM)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not _command_is_server(directory, pid):
            pid_path.unlink(missing_ok=True)
            logger.info("Stopped installed server process %s.", pid)
            return
        time.sleep(0.1)
    if _command_is_server(directory, pid):
        os.kill(pid, signal.SIGKILL)
    pid_path.unlink(missing_ok=True)
    logger.info("Stopped installed server process %s.", pid)


def start_server(directory, progress, timeout=60):
    directory = Path(directory).expanduser().resolve()
    settings = json.loads((directory / "installation.json").read_text(encoding="utf-8"))
    port = int(_read_server_properties(directory, settings["spring"])["server.port"])
    with socket.socket() as probe:
        try:
            probe.bind(("127.0.0.1", port))
        except OSError as error:
            raise RuntimeError(f"Port {port} is already in use; the installed server was not started.") from error
    environment = child_environment()
    environment.update(server_environment(directory, settings))
    logger.info("Starting the installed SubSpace server.")
    log_path = directory / "server.log"
    raw_log_size = _read_server_properties(directory, settings["spring"])["logging.max-size-bytes"]
    if not str(raw_log_size).isdigit() or int(raw_log_size) <= 0:
        raise ValueError("logging.max-size-bytes must be greater than zero.")
    log_size = int(raw_log_size)
    log_path.touch(exist_ok=True)
    log_path.chmod(0o600)
    process = subprocess.Popen(
        [settings["java"], "-jar", str(directory / "server.jar")],
        cwd=directory, env=environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        start_new_session=True)
    _capture_process_log(process, log_path, log_size)
    try:
        deadline = time.monotonic() + timeout
        progress(0, "Waiting for the server to listen")
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"Server exited with code {process.returncode}; see server.log.")
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                    pid_path = _server_pid_path(directory)
                    temporary = pid_path.with_suffix(".pid.tmp")
                    temporary.write_text(str(process.pid), encoding="utf-8")
                    temporary.chmod(0o600)
                    temporary.replace(pid_path)
                    logger.info("Installed server is listening on port %s.", port)
                    progress(100, "Server ready")
                    return process
            except (ConnectionRefusedError, TimeoutError):
                time.sleep(0.1)
        raise TimeoutError("Server startup timed out; see server.log.")
    except Exception:
        logger.exception("Installed server startup failed.")
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)
        raise


def start_client(directory):
    directory = Path(directory).expanduser().resolve()
    logger.info("Starting the installed SubSpace client.")
    return subprocess.Popen([str(directory / "SubSpace-client")], cwd=directory,
                            env=child_environment(), start_new_session=True)
