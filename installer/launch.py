import json
import logging
from pathlib import Path
import socket
import subprocess
import time

from installer.core import child_environment


logger = logging.getLogger(__name__)


def start_server(directory, progress, timeout=60):
    directory = Path(directory).expanduser().resolve()
    settings = json.loads((directory / "installation.json").read_text(encoding="utf-8"))
    port = settings["port"]
    with socket.socket() as probe:
        try:
            probe.bind(("127.0.0.1", port))
        except OSError as error:
            raise RuntimeError(f"Port {port} is already in use; the installed server was not started.") from error
    environment = child_environment()
    environment["SUBSPACE_HOME"] = str(directory)
    environment["SPRING_APPLICATION_JSON"] = json.dumps(settings["spring"])
    logger.info("Starting the installed SubSpace server.")
    with (directory / "server.log").open("a", encoding="utf-8") as log:
        (directory / "server.log").chmod(0o600)
        process = subprocess.Popen(
            [settings["java"], "-jar", str(directory / "server.jar")],
            cwd=directory, env=environment, stdout=log, stderr=subprocess.STDOUT,
            start_new_session=True)
    try:
        deadline = time.monotonic() + timeout
        progress(0, "Waiting for the server to listen")
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"Server exited with code {process.returncode}; see server.log.")
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.2):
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
