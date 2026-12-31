# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json
import multiprocessing
import os
import secrets
import socket
import sqlite3
import subprocess
import time
import zipfile

from controller.data_transfer_objects.user_model import UserBuilder


def discover_server_jar(project):
    jars = [path for path in (project / "build" / "libs").glob("*.jar")
            if not path.name.endswith("-plain.jar")]
    if not jars:
        raise FileNotFoundError(
            f"No executable server jar in {project / 'build' / 'libs'}. "
            "Build with ./gradlew bootJar or pass --live-build.")
    return max(jars, key=lambda path: path.stat().st_mtime)


def seed_database(jar, database, client_count=3):
    """Use the running artifact's schema/seed scripts, only on a new database."""
    if database.exists():
        raise FileExistsError(f"Refusing to initialize an existing database: {database}")
    with zipfile.ZipFile(jar) as archive:
        scripts = [archive.read(f"BOOT-INF/classes/script/init_db_{name}.sql").decode("utf-8")
                   for name in ("create", "load")]
    with sqlite3.connect(database) as connection:
        for script in scripts:
            connection.executescript(script)
        groups = dict(connection.execute("SELECT name, id FROM PropertyGroup"))
        roles = connection.execute(
            "SELECT id, value FROM Property WHERE groupId = ?", (groups["roles"],)).fetchall()
        admin_roles = [str(role_id) for role_id, value in roles
                       if json.loads(base64.b64decode(value))["superAdmin"]]
        if len(admin_roles) != 1:
            raise ValueError("Server seed must contain exactly one super-admin role")
        # Remove the bundled login; the only users in this disposable database are test users.
        connection.execute("DELETE FROM Property WHERE groupId = ?", (groups["users"],))
        users = []
        for number in range(1, client_count + 1):
            password = secrets.token_urlsafe(24)
            user = UserBuilder().with_first_name("Live").with_last_name(str(number)).with_password(
                UserBuilder.hash_password(password)).with_role_ids(admin_roles).build()
            payload = vars(user).copy()
            payload.pop("id")
            cursor = connection.execute(
                "INSERT INTO Property (groupId, name, value) VALUES (?, ?, ?)",
                (groups["users"], f"Live.{number}",
                 base64.b64encode(json.dumps(payload).encode("utf-8")).decode("ascii")))
            users.append({"user_id": str(cursor.lastrowid), "user_name": f"Live {number}",
                          "password": password})
    return users


def stop_process(process, timeout=10):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=timeout)


class LiveServer:
    def __init__(self, jar, directory, encrypted=True, properties=None):
        self.jar = jar.resolve()
        self.directory = directory
        self.encrypted = encrypted
        # extra Spring properties, e.g. {"subspace.system.name": "Alpha"}
        self.properties = dict(properties or {})
        self.process = None
        self.log = None
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            self.port = listener.getsockname()[1]

    def start(self, timeout=60):
        environment = os.environ.copy()
        environment["SPRING_APPLICATION_JSON"] = json.dumps({
            "subspace.home": str(self.directory),
            "spring.datasource.url": f"jdbc:sqlite:{self.directory / 'subspace_db.sqlite'}",
            "server.port": self.port,
            "useEncryption": self.encrypted,
            "logging.level.root": "info",
            "email.smtp.host": "smtp.example.invalid",
            "email.smtp.port": "587",
            "email.smtp.username": "live-test@example.invalid",
            "email.smtp.password": "live-test-password",
            **self.properties,
        })
        self.log = (self.directory / "server.log").open("w", encoding="utf-8")
        try:
            # Starter treats any command-line argument as a DB command and exits.
            self.process = subprocess.Popen(
                ["java", "-jar", str(self.jar)], cwd=self.directory, env=environment,
                stdout=self.log, stderr=subprocess.STDOUT)
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                if self.process.poll() is not None:
                    raise RuntimeError(f"Server exited with code {self.process.returncode}")
                try:
                    with socket.create_connection(("127.0.0.1", self.port), timeout=0.2):
                        return
                except (ConnectionRefusedError, TimeoutError):
                    time.sleep(0.1)
            raise TimeoutError(f"Server did not listen on port {self.port} within {timeout}s")
        except Exception:
            self.close()
            raise

    def close(self):
        try:
            if self.process is not None:
                stop_process(self.process)
        finally:
            if self.log is not None:
                self.log.close()


def server_build_version(jar):
    """Version Spring Boot recorded from build.gradle in the jar's build-info.properties."""
    with zipfile.ZipFile(jar) as archive:
        names = set(archive.namelist())
        entry = next(name for name in ("BOOT-INF/classes/META-INF/build-info.properties",
                                       "META-INF/build-info.properties") if name in names)
        lines = archive.read(entry).decode("utf-8").splitlines()
    return dict(line.split("=", 1) for line in lines if "=" in line and not line.startswith("#"))["build.version"]


class LiveClient:
    def __init__(self, config, directory, visible=False, ui_version=None):
        """ui_version overrides the worker's UI_VERSION to simulate an incompatible UI build."""
        from tests.live.ui_worker import run_client

        self.directory = directory
        self.directory.mkdir(exist_ok=True)
        spawn = multiprocessing.get_context("spawn")
        self.connection, child_connection = spawn.Pipe()
        self.process = spawn.Process(
            target=run_client, args=(child_connection, config, str(directory), visible, ui_version))
        try:
            self.process.start()
        finally:
            child_connection.close()

    def receive(self, timeout=40):
        if not self.connection.poll(timeout):
            raise TimeoutError(
                f"UI client did not respond within {timeout}s "
                f"(exit={self.process.exitcode}); see {self.directory / 'client.log'}")
        try:
            response = self.connection.recv()
        except EOFError as error:
            raise RuntimeError(f"UI client exited; see {self.directory / 'client.log'}") from error
        if not response["ok"]:
            raise RuntimeError(response["error"])
        return response["result"]

    def ready(self):
        return self.receive()

    def command(self, action, *, response_timeout=40, **parameters):
        self.connection.send({"action": action, **parameters})
        return self.receive(timeout=response_timeout)

    def close(self):
        try:
            if self.process.is_alive():
                try:
                    self.command("shutdown")
                except (BrokenPipeError, EOFError, RuntimeError):
                    pass  # The client already exited, e.g. after a rejected logon.
                self.process.join(10)
        finally:
            if self.process.is_alive():
                self.process.terminate()
                self.process.join(10)
            if self.process.is_alive():
                self.process.kill()
                self.process.join(10)
            self.connection.close()
