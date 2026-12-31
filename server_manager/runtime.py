# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
from contextlib import closing, contextmanager
from dataclasses import dataclass
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import tempfile

from installer.core import child_environment
from installer.server_properties import (
    PROPERTY_DEFAULTS,
    REQUIRED_PROPERTY_VALUES,
    default_server_properties,
    validate_server_properties,
)
from server_manager.paths import manager_home


logger = logging.getLogger(__name__)

INSTALLED = "installed"
DEVELOPMENT = "development"
DATABASE_NAME = "subspace_db.sqlite"
TAIL_LINES = 500
# GUI apps and launchd jobs get a minimal PATH; include the usual Java and tool locations.
SERVICE_PATH = "/usr/bin:/bin:/usr/sbin:/sbin:/usr/local/bin:/opt/homebrew/bin"
ROLE_BOOLEAN_FIELDS = (
    "enabled", "superAdmin", "viewProps", "editProps", "viewFeeds", "subscribeFeeds",
    "viewMessages", "postMessages", "viewUsers", "chatRooms", "sixDegrees",
    "userLookup", "allPlugins", "connectRemotely", "limitConnTime", "limitDailyConns",
)


@dataclass(frozen=True)
class ServerTarget:
    """A server the manager controls: an installed home or a SubSpace-Server project's development build."""

    kind: str
    path: Path

    def __post_init__(self):
        if self.kind not in (INSTALLED, DEVELOPMENT):
            raise ValueError(f"Unknown server kind: {self.kind}")
        object.__setattr__(self, "path", Path(self.path).expanduser().resolve())

    @property
    def key(self):
        return hashlib.sha256(f"{self.kind}:{self.path}".encode("utf-8")).hexdigest()[:12]

    @property
    def name(self):
        if self.kind == DEVELOPMENT:
            return f"{self.path.name} (development build)"
        return self.path.name

    def to_json(self):
        return {"kind": self.kind, "path": str(self.path)}

    @classmethod
    def from_json(cls, value):
        return cls(str(value["kind"]), Path(str(value["path"])))


def state_directory(target):
    """Private per-server folder for the jar snapshot, supervisor output and exit status."""
    directory = manager_home() / "servers" / target.key
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    return directory


def find_java(configured=None):
    if configured:
        return str(configured)
    java_home = os.environ.get("JAVA_HOME")
    if java_home and (Path(java_home) / "bin" / "java").is_file():
        return str(Path(java_home) / "bin" / "java")
    search_path = os.pathsep.join(filter(None, (os.environ.get("PATH"), SERVICE_PATH)))
    return shutil.which("java", path=search_path) or "java"


class ServerRuntime:
    """Files, settings and data of one server, independent of how its process is supervised."""

    def __init__(self, target):
        self.target = target
        if target.kind == INSTALLED:
            self.directory = target.path
            self.manifest_path = self.directory / "installation.json"
            if not self.manifest_path.is_file():
                raise ValueError(f"{self.directory} is not a SubSpace installation (installation.json is missing).")
            self.settings = json.loads(self.manifest_path.read_text(encoding="utf-8"))
            self.properties_path = self.directory / "server.properties"
            self.client_path = self.directory / "SubSpace-client"
        else:
            self.directory = target.path / "build" / "libs"
            self.manifest_path = None
            self.settings = {"spring": {"spring.datasource.url": f"jdbc:sqlite:{DATABASE_NAME}"}}
            self.properties_path = self.directory / "application.properties"
            self.client_path = None
        if not isinstance(self.settings.get("spring", {}), dict):
            raise ValueError("installation.json must contain a spring settings object.")
        self.database_path = self._database_path()
        self.log_path = self.directory / "server.log"
        self.pid_path = self.directory / "server.pid"

    def _database_path(self):
        url = self.settings.get("spring", {}).get("spring.datasource.url", f"jdbc:sqlite:{DATABASE_NAME}")
        prefix = "jdbc:sqlite:"
        if not isinstance(url, str) or not url.startswith(prefix):
            raise ValueError("The server must use a SQLite database.")
        name = url[len(prefix):]
        if not name or name == ":memory:" or name.startswith("file:"):
            raise ValueError("The server must use a regular SQLite database file.")
        database = Path(name)
        return database.resolve() if database.is_absolute() else (self.directory / database).resolve()

    @property
    def java(self):
        return find_java(self.settings.get("java"))

    @property
    def server_jar(self):
        if self.target.kind == INSTALLED:
            jar = self.directory / "server.jar"
            if not jar.is_file():
                raise FileNotFoundError(f"No installed server jar found at {jar}.")
            return jar
        jars = sorted(self.directory.glob("*.jar"), key=lambda path: path.stat().st_mtime, reverse=True)
        preferred = [jar for jar in jars if not jar.name.endswith("-plain.jar")]
        if not preferred:
            raise FileNotFoundError(f"No server jar found in {self.directory}. Build it with ./gradlew bootJar.")
        return preferred[0]

    @property
    def can_open_client(self):
        return self.client_path is not None and self.client_path.is_file()

    def read_properties(self):
        values = {}
        if self.properties_path.exists():
            for line in self.properties_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    values[key.strip()] = value.strip()
        spring = self.settings.get("spring", {})
        result = {}
        for key, default in default_server_properties(self.directory).items():
            value = values.get(key, spring.get(key, default))
            result[key] = str(value).lower() if isinstance(value, bool) else str(value)
        return result

    def save_properties(self, values):
        validated = validate_server_properties(values)
        content = "".join(f"{key}={validated[key]}\n" for key in PROPERTY_DEFAULTS)
        self.directory.mkdir(parents=True, exist_ok=True)
        temporary = self.properties_path.with_suffix(".properties.tmp")
        temporary.write_text(content, encoding="utf-8")
        temporary.chmod(0o600)
        temporary.replace(self.properties_path)
        logger.info("Saved server settings in %s.", self.properties_path)
        return validated

    def port(self):
        port = self.read_properties()["server.port"]
        if not port.isdigit() or not 1 <= int(port) <= 65535:
            raise ValueError(f"The configured server port is invalid: {port}")
        return int(port)

    def max_log_size(self):
        size = self.read_properties()["logging.max-size-bytes"]
        if not size.isdigit() or not 1 <= int(size) <= 2147483647:
            raise ValueError("logging.max-size-bytes must be between 1 and 2147483647.")
        return int(size)

    def environment(self):
        spring = dict(self.settings.get("spring", {}))
        spring.update(self.read_properties())
        spring["spring.datasource.url"] = f"jdbc:sqlite:{self.database_path}"
        for key, required in REQUIRED_PROPERTY_VALUES.items():
            if str(spring.get(key)).lower() != required:
                logger.warning("Overriding %s=%s with required value %s.", key, spring.get(key), required)
                spring[key] = required
        environment = child_environment()
        environment["PATH"] = os.pathsep.join(filter(None, (environment.get("PATH"), SERVICE_PATH)))
        environment["SUBSPACE_HOME"] = str(self.directory)
        environment["SPRING_APPLICATION_JSON"] = json.dumps(spring)
        return environment

    def snapshot_jar(self, directory):
        """Copy the jar so rebuilding or replacing the original cannot corrupt the running server."""
        jar = self.server_jar
        before = jar.stat()
        descriptor, name = tempfile.mkstemp(prefix="server-", suffix=".jar", dir=directory)
        os.close(descriptor)
        snapshot = Path(name)
        try:
            shutil.copyfile(jar, snapshot)
            after = jar.stat()
            if (before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns):
                raise RuntimeError("The server jar changed while it was copied. Retry after the build finishes.")
        except BaseException:
            snapshot.unlink(missing_ok=True)
            raise
        return snapshot

    def run_java(self, arguments):
        self.directory.mkdir(parents=True, exist_ok=True)
        command = [self.java, "-jar", str(self.server_jar), *arguments]
        logger.info("Running server command %s for %s.", " ".join(arguments), self.target.name)
        try:
            result = subprocess.run(command, cwd=self.directory, env=self.environment(),
                                    capture_output=True, text=True, timeout=300, check=False)
        except (OSError, subprocess.TimeoutExpired) as error:
            logger.exception("Server command failed.")
            raise RuntimeError(f"Unable to run server command: {error}") from error
        if result.returncode:
            output = (result.stderr or result.stdout or "Unknown server error").strip()
            logger.error("Server command %s exited with %s.", " ".join(arguments), result.returncode)
            raise RuntimeError(output)
        logger.info("Server command %s completed.", " ".join(arguments))
        return ((result.stdout or "") + (result.stderr or "")).strip()

    def database_command(self, argument):
        if argument not in ("--create-db", "--load-db"):
            raise ValueError(f"Unsupported database command: {argument}")
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.database_path.touch(exist_ok=True)
        return self.run_java([argument])

    def logs(self, full=False):
        if not self.log_path.exists():
            return "No server log is available yet. Start the server first."
        try:
            content = self.log_path.read_text(encoding="utf-8", errors="replace")
        except OSError as error:
            raise RuntimeError(f"Unable to read server log: {error}") from error
        if not full:
            content = "\n".join(content.splitlines()[-TAIL_LINES:])
        return content or "The server log is empty."

    def _group_id(self, connection, name):
        row = connection.execute("SELECT id FROM PropertyGroup WHERE name = ?", (name,)).fetchone()
        if row is None:
            raise ValueError(f"Property group '{name}' is missing. Create and load the database first.")
        return int(row[0])

    @contextmanager
    def _connect(self):
        """Open the database for one transaction and always close it."""
        if not self.database_path.exists():
            raise ValueError("The database does not exist yet. Create and load it first.")
        with closing(sqlite3.connect(self.database_path)) as connection, connection:
            yield connection

    @staticmethod
    def _decode(encoded):
        try:
            return base64.b64decode(encoded, validate=True).decode("utf-8")
        except (ValueError, UnicodeError):
            return encoded

    @staticmethod
    def _encode(value):
        return base64.b64encode(value.encode("utf-8")).decode("ascii")

    def _records(self, group, field):
        with self._connect() as connection:
            group_id = self._group_id(connection, group)
            rows = connection.execute(
                "SELECT id, name, value FROM Property WHERE groupId = ? ORDER BY id", (group_id,))
            result = []
            for property_id, name, value in rows:
                try:
                    record = json.loads(self._decode(value))
                except json.JSONDecodeError:
                    logger.warning("Skipping unreadable %s record %s.", group, property_id)
                    continue
                result.append({"id": property_id, "property_name": name, field: record})
            return result

    def users(self):
        return self._records("users", "user")

    def roles(self):
        return self._records("roles", "role")

    def save_user(self, property_id, user):
        if not user["firstName"].strip() or not user["lastName"].strip():
            raise ValueError("First and last name are required.")
        if not user["passwordHash"]:
            raise ValueError("A password is required for every user.")
        name = f"{user['firstName'].strip()}.{user['lastName'].strip()}"
        value = self._encode(json.dumps(user, separators=(",", ":")))
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            group_id = self._group_id(connection, "users")
            duplicate = connection.execute(
                "SELECT id FROM Property WHERE groupId = ? AND lower(trim(name)) = lower(?) AND id <> ?",
                (group_id, name, property_id or 0)).fetchone()
            if duplicate:
                logger.warning("Rejected duplicate user name for property id %s.", property_id)
                raise ValueError("This user name already exists. Choose a different first or last name.")
            self._upsert(connection, group_id, property_id, name, value)
        logger.info("%s user record %s.", "Created" if property_id is None else "Updated", property_id or name)

    def save_role(self, property_id, role):
        if not role["name"].strip():
            raise ValueError("Role name is required.")
        name = re.sub(r"\s+", "", role["name"].strip()) + "Role"
        value = self._encode(json.dumps(role, separators=(",", ":")))
        with self._connect() as connection:
            self._upsert(connection, self._group_id(connection, "roles"), property_id, name, value)
        logger.info("%s role record %s.", "Created" if property_id is None else "Updated", property_id or name)

    @staticmethod
    def _upsert(connection, group_id, property_id, name, value):
        if property_id is None:
            connection.execute("INSERT INTO Property (name, value, groupId) VALUES (?, ?, ?)",
                               (name, value, group_id))
        else:
            connection.execute("UPDATE Property SET name = ?, value = ? WHERE id = ? AND groupId = ?",
                               (name, value, property_id, group_id))

    def _delete(self, group, property_id):
        with self._connect() as connection:
            connection.execute("DELETE FROM Property WHERE id = ? AND groupId = ?",
                               (property_id, self._group_id(connection, group)))
        logger.info("Deleted %s record %s.", group[:-1], property_id)

    def delete_user(self, property_id):
        self._delete("users", property_id)

    def delete_role(self, property_id):
        self._delete("roles", property_id)

    def open_client(self):
        if not self.can_open_client:
            raise RuntimeError("This server has no installed SubSpace client.")
        logger.info("Opening the installed SubSpace client from %s.", self.directory)
        return subprocess.Popen([str(self.client_path)], cwd=self.directory,
                                env=child_environment(), start_new_session=True)


def hash_password(clear_text):
    return hashlib.sha256(clear_text.encode("utf-8")).hexdigest()


def default_role():
    role = {field: False for field in ROLE_BOOLEAN_FIELDS}
    role.update({
        "name": "", "dateCreated": "", "minutesLimit": "", "minutesLeft": "",
        "maxDailyConns": "", "accessiblePluginIds": [],
    })
    role["enabled"] = True
    return role
