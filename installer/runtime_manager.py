import base64
import hashlib
import json
import logging
import re
import sqlite3
import subprocess
from pathlib import Path

from installer import launch
from utils.bounded_log import DEFAULT_LOG_SIZE_BYTES


logger = logging.getLogger(__name__)

PROPERTY_DEFAULTS = {
    "logging.level.root": "info",
    "logging.max-size-bytes": str(DEFAULT_LOG_SIZE_BYTES),
    "tosser.maxAgeMillis": "20000",
    "tosser.cleanupIntervalMillis": "5000",
    "server.port": "1776",
    "useEncryption": "true",
}
ROLE_BOOLEAN_FIELDS = (
    "enabled", "superAdmin", "viewProps", "editProps", "viewFeeds", "subscribeFeeds",
    "viewMessages", "postMessages", "viewUsers", "chatRooms", "sixDegrees",
    "userLookup", "allPlugins", "connectRemotely", "limitConnTime", "limitDailyConns",
)


class RuntimeManager:
    def __init__(self, directory, start_server_fn=None):
        self.directory = Path(directory).expanduser().resolve()
        self.manifest_path = self.directory / "installation.json"
        self.settings = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        self.properties_path = self.directory / "server.properties"
        self.database_path = self._database_path()
        self.server_jar = self.directory / "server.jar"
        self._start_server = start_server_fn or launch.start_server

    def _database_path(self):
        url = self.settings.get("spring", {}).get("spring.datasource.url", "")
        prefix = "jdbc:sqlite:"
        if not isinstance(url, str) or not url.startswith(prefix):
            raise ValueError("The installation must use a SQLite database.")
        name = url[len(prefix):]
        if not name or name == ":memory:" or name.startswith("file:"):
            raise ValueError("The installation must use a regular SQLite database file.")
        database = Path(name)
        return database.resolve() if database.is_absolute() else (self.directory / database).resolve()

    def read_properties(self):
        values = {}
        if self.properties_path.exists():
            for line in self.properties_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    values[key.strip()] = value.strip()
        spring = self.settings.get("spring", {})
        return {
            key: values.get(key, str(spring.get(key, default)).lower()
                            if isinstance(spring.get(key, default), bool)
                            else str(spring.get(key, default)))
            for key, default in PROPERTY_DEFAULTS.items()
        }

    def save_properties(self, values):
        validated = {}
        for key in PROPERTY_DEFAULTS:
            value = str(values[key]).strip()
            if "\n" in value or "\r" in value or "\0" in value:
                raise ValueError(f"{key} cannot contain line breaks.")
            if key == "logging.level.root" and value.lower() not in {
                    "trace", "debug", "info", "warn", "error"}:
                raise ValueError("Choose a valid logging level.")
            if key == "logging.max-size-bytes" and (
                    not value.isdigit() or not 1 <= int(value) <= 2147483647):
                raise ValueError("logging.max-size-bytes must be between 1 and 2147483647.")
            if key in {"tosser.maxAgeMillis", "tosser.cleanupIntervalMillis"}:
                if not value.isdigit() or int(value) <= 0:
                    raise ValueError(f"{key} must be a positive number.")
            if key == "server.port" and (not value.isdigit() or not 1 <= int(value) <= 65535):
                raise ValueError("Server port must be between 1 and 65535.")
            if key == "useEncryption" and value.lower() not in {"true", "false"}:
                raise ValueError("Encryption must be enabled or disabled.")
            validated[key] = value.lower() if key == "useEncryption" else value
        content = "".join(f"{key}={validated[key]}\n" for key in PROPERTY_DEFAULTS)
        temporary = self.properties_path.with_suffix(".properties.tmp")
        temporary.write_text(content, encoding="utf-8")
        temporary.chmod(0o600)
        temporary.replace(self.properties_path)
        logger.info("Saved installed server settings in %s.", self.properties_path)
        return validated

    def status(self):
        return launch.server_status(self.directory)

    def start(self, progress):
        return self._start_server(self.directory, progress)

    def stop(self):
        launch.stop_server(self.directory)

    def restart(self, progress):
        status, _, managed = self.status()
        if status == "running":
            if not managed:
                raise RuntimeError("The server is running but was not started by this launcher.")
            self.stop()
        return self.start(progress)

    def java_environment(self):
        return launch.server_environment(self.directory, self.settings)

    def run_java(self, arguments):
        command = [self.settings["java"], "-jar", str(self.server_jar), *arguments]
        try:
            result = subprocess.run(command, cwd=self.directory, env=self.java_environment(),
                                    capture_output=True, text=True, timeout=300, check=False)
        except (OSError, subprocess.TimeoutExpired) as error:
            logger.exception("Installed server command failed.")
            raise RuntimeError(f"Unable to run server command: {error}") from error
        if result.returncode:
            output = (result.stderr or result.stdout or "Unknown server error").strip()
            raise RuntimeError(output)
        return ((result.stdout or "") + (result.stderr or "")).strip()

    def database_command(self, argument, progress):
        logger.info("Starting installed server database operation %s.", argument)
        status, _, managed = self.status()
        was_running = status == "running"
        if was_running and not managed:
            raise RuntimeError("Stop the server started by another process before database maintenance.")
        if was_running:
            progress(10, "Stopping the server for database maintenance")
            self.stop()
        try:
            self.database_path.parent.mkdir(parents=True, exist_ok=True)
            self.database_path.touch(exist_ok=True)
            progress(30, "Running database maintenance")
            output = self.run_java([argument])
        finally:
            if was_running:
                progress(90, "Restarting the server")
                self.start(lambda _value, _text: None)
        progress(100, "Database maintenance complete")
        return output

    def logs(self, full=False):
        path = self.directory / "server.log"
        if not path.exists():
            return "No server log is available yet. Start the server first."
        try:
            content = path.read_text(encoding="utf-8", errors="replace")
        except OSError as error:
            raise RuntimeError(f"Unable to read server log: {error}") from error
        if not full:
            content = "\n".join(content.splitlines()[-500:])
        return content or "The server log is empty."

    def _group_id(self, connection, name):
        row = connection.execute("SELECT id FROM PropertyGroup WHERE name = ?", (name,)).fetchone()
        if row is None:
            raise ValueError(f"Property group '{name}' is missing. Create and load the database first.")
        return int(row[0])

    @staticmethod
    def _decode(encoded):
        try:
            return base64.b64decode(encoded, validate=True).decode("utf-8")
        except (ValueError, UnicodeError):
            return encoded

    @staticmethod
    def _encode(value):
        return base64.b64encode(value.encode("utf-8")).decode("ascii")

    def users(self):
        with sqlite3.connect(self.database_path) as connection:
            group_id = self._group_id(connection, "users")
            rows = connection.execute(
                "SELECT id, name, value FROM Property WHERE groupId = ? ORDER BY id", (group_id,))
            result = []
            for property_id, name, value in rows:
                try:
                    user = json.loads(self._decode(value))
                except json.JSONDecodeError:
                    continue
                result.append({"id": property_id, "property_name": name, "user": user})
            return result

    def roles(self):
        with sqlite3.connect(self.database_path) as connection:
            group_id = self._group_id(connection, "roles")
            rows = connection.execute(
                "SELECT id, name, value FROM Property WHERE groupId = ? ORDER BY id", (group_id,))
            result = []
            for property_id, name, value in rows:
                try:
                    role = json.loads(self._decode(value))
                except json.JSONDecodeError:
                    continue
                result.append({"id": property_id, "property_name": name, "role": role})
            return result

    def save_user(self, property_id, user):
        if not user["firstName"].strip() or not user["lastName"].strip():
            raise ValueError("First and last name are required.")
        if not user["passwordHash"]:
            raise ValueError("A password is required for every user.")
        name = f"{user['firstName'].strip()}.{user['lastName'].strip()}"
        value = self._encode(json.dumps(user, separators=(",", ":")))
        with sqlite3.connect(self.database_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            group_id = self._group_id(connection, "users")
            duplicate = connection.execute(
                "SELECT id FROM Property WHERE groupId = ? AND lower(trim(name)) = lower(?) AND id <> ?",
                (group_id, name, property_id or 0)).fetchone()
            if duplicate:
                logger.warning("Rejected duplicate user name for property id %s.", property_id)
                raise ValueError("This user name already exists. Choose a different first or last name.")
            if property_id is None:
                connection.execute("INSERT INTO Property (name, value, groupId) VALUES (?, ?, ?)",
                                   (name, value, group_id))
            else:
                connection.execute("UPDATE Property SET name = ?, value = ? WHERE id = ? AND groupId = ?",
                                   (name, value, property_id, group_id))
        logger.info("%s user record %s.", "Created" if property_id is None else "Updated", property_id or name)

    def delete_user(self, property_id):
        with sqlite3.connect(self.database_path) as connection:
            group_id = self._group_id(connection, "users")
            connection.execute("DELETE FROM Property WHERE id = ? AND groupId = ?", (property_id, group_id))
        logger.info("Deleted user record %s.", property_id)

    def save_role(self, property_id, role):
        if not role["name"].strip():
            raise ValueError("Role name is required.")
        name = re.sub(r"\s+", "", role["name"].strip()) + "Role"
        value = self._encode(json.dumps(role, separators=(",", ":")))
        with sqlite3.connect(self.database_path) as connection:
            group_id = self._group_id(connection, "roles")
            if property_id is None:
                connection.execute("INSERT INTO Property (name, value, groupId) VALUES (?, ?, ?)",
                                   (name, value, group_id))
            else:
                connection.execute("UPDATE Property SET name = ?, value = ? WHERE id = ? AND groupId = ?",
                                   (name, value, property_id, group_id))
        logger.info("%s role record %s.", "Created" if property_id is None else "Updated", property_id or name)

    def delete_role(self, property_id):
        with sqlite3.connect(self.database_path) as connection:
            group_id = self._group_id(connection, "roles")
            connection.execute("DELETE FROM Property WHERE id = ? AND groupId = ?", (property_id, group_id))
        logger.info("Deleted role record %s.", property_id)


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
