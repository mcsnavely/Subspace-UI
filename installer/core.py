# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
from configparser import ConfigParser
from contextlib import closing, nullcontext
from dataclasses import dataclass, field
import hashlib
import json
import logging
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import zipfile

from config import SYSTEM_COLOR_SCHEME
from controller.data_transfer_objects.user_model import UserBuilder
from installer.database_upgrade import DatabaseUpgradeError, upgrade_database
from installer.previous_installation import CLIENT_PROPERTIES, DATABASE_NAME, update_client_properties
from installer.server_properties import (
    default_server_properties,
    spring_application_values,
    validate_server_properties,
)


logger = logging.getLogger(__name__)
JAVA_MINIMUM = 19
PAYLOAD_FILES = ("server.jar", "client.zip", "theme-builder.zip", "ui.zip", "server-manager.zip")
MANAGER_APP = "SubSpace Server.app"
MANAGER_EXECUTABLE = "SubSpace-server-manager"


@dataclass(frozen=True)
class InstallOptions:
    directory: Path
    user_id: int
    first_name: str
    last_name: str
    password: str = field(repr=False)
    port: int = 1776
    server_properties: dict = field(default_factory=dict, repr=False)

    def resolved_server_properties(self, directory=None):
        properties = default_server_properties(directory or self.directory, self.port)
        properties.update(self.server_properties)
        if str(properties["server.port"]) != str(self.port):
            raise ValueError("The configured server port must match the client connection port.")
        return validate_server_properties(properties)

    def validate(self):
        if type(self.user_id) is not int or not 1 <= self.user_id <= 9223372036854775807:
            raise ValueError("Administrator user ID must be a positive 64-bit integer.")
        if not self.first_name.strip() or not self.last_name.strip():
            raise ValueError("Administrator first and last names are required.")
        if not self.password or any(character in self.password for character in "\r\n\0"):
            raise ValueError("A password without line breaks or NUL characters is required.")
        if self.password != self.password.strip():
            raise ValueError("The password cannot start or end with whitespace (client properties trim it).")
        if any(character in self.first_name + self.last_name for character in "\r\n\0"):
            raise ValueError("Administrator names cannot contain line breaks or NUL characters.")
        if type(self.port) is not int or not 1024 <= self.port <= 65535:
            raise ValueError("Server port must be between 1024 and 65535.")
        installation_destination(self.directory)
        self.resolved_server_properties()


def empty_destination(directory):
    directory = Path(directory).expanduser().absolute()
    if any(character in str(directory) for character in "\r\n\0"):
        raise ValueError("The installation folder cannot contain line breaks or NUL characters.")
    if directory.is_symlink():
        raise ValueError("The installation folder cannot be a symbolic link.")
    if directory.exists() and (not directory.is_dir() or any(directory.iterdir())):
        raise FileExistsError("Choose a new or empty folder; existing installations are never overwritten.")
    return directory


def installation_destination(directory):
    directory = Path(directory).expanduser().absolute()
    if any(character in str(directory) for character in "\r\n\0"):
        raise ValueError("The installation folder cannot contain line breaks or NUL characters.")
    if directory.is_symlink():
        raise ValueError("The installation folder cannot be a symbolic link.")
    if not directory.exists() or directory.is_dir() and not any(directory.iterdir()):
        return directory, False
    if not directory.is_dir():
        raise FileExistsError("Choose a new, empty, or existing SubSpace installation folder.")
    manifest = directory / "installation.json"
    database = directory / DATABASE_NAME
    if any(path.is_symlink() or not path.is_file() for path in (manifest, database, directory / "server.jar")):
        raise FileExistsError(
            "This nonempty folder is not a recognized SubSpace installation; it cannot be used. "
            "Existing database contents will not be included in a fresh installation elsewhere.")
    try:
        settings = json.loads(manifest.read_text(encoding="utf-8"))
        url = settings["spring"]["spring.datasource.url"]
        if not isinstance(url, str) or not url.startswith("jdbc:sqlite:"):
            raise ValueError("not a SQLite file")
        name = url.removeprefix("jdbc:sqlite:")
        if not name or name == ":memory:" or name.startswith("file:"):
            raise ValueError("not a regular SQLite file")
        configured = Path(name)
        configured = configured if configured.is_absolute() else directory / configured
        if configured.resolve() != database.resolve():
            raise ValueError("database is outside the installation")
    except (OSError, ValueError, TypeError, KeyError) as error:
        raise ValueError(
            "The existing installation's database location cannot be verified; this folder cannot be used. "
            "Existing database contents will not be included in a fresh installation elsewhere.") from error
    return directory, True


def _check_installation_stopped(directory):
    pid_file = directory / "server.pid"
    if pid_file.exists():
        try:
            pid = int(pid_file.read_text(encoding="utf-8").strip())
            if pid <= 0:
                raise ValueError("invalid server PID")
            os.kill(pid, 0)
        except ProcessLookupError:
            pass
        except PermissionError as error:
            raise RuntimeError("Cannot verify that the existing server is stopped.") from error
        except (OSError, ValueError) as error:
            raise RuntimeError("Cannot verify the existing server PID; stop the server before upgrading.") from error
        else:
            raise RuntimeError("Stop the existing server before upgrading.")
    paths = [directory / DATABASE_NAME, directory / "server.jar"]
    paths.extend(directory / (DATABASE_NAME + suffix) for suffix in ("-wal", "-shm"))
    paths = [str(path) for path in paths if path.exists()]
    try:
        result = subprocess.run(["lsof", "-t", *paths], capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise RuntimeError("Cannot verify that the existing database is unused; lsof is required.") from error
    if result.returncode not in (0, 1) or result.stderr.strip():
        raise RuntimeError("Cannot verify that the existing database is unused with lsof.")
    try:
        processes = {int(line) for line in result.stdout.splitlines()}
    except ValueError as error:
        raise RuntimeError("Cannot interpret the existing database usage check.") from error
    if processes - {os.getpid()}:
        raise RuntimeError("Stop the existing server and close other programs using its database before upgrading.")


def _copy_installation(directory, stage):
    replaced = {"server.jar", "SubSpace-client", "SubSpace-theme-builder", MANAGER_APP, MANAGER_EXECUTABLE,
                "ui", CLIENT_PROPERTIES,
                "installation.json", "server.properties", "server.pid", DATABASE_NAME,
                DATABASE_NAME + "-wal", DATABASE_NAME + "-shm", DATABASE_NAME + "-journal"}

    def ignore(path, names):
        return replaced.intersection(names) if Path(path) == directory else set()

    shutil.copytree(directory, stage, symlinks=True, dirs_exist_ok=True, ignore=ignore)


def _publish_upgrade(directory, stage, original_stat):
    if (directory.stat().st_dev, directory.stat().st_ino) != (original_stat.st_dev, original_stat.st_ino):
        raise RuntimeError("The existing installation changed during the upgrade.")
    backup_root = Path(tempfile.mkdtemp(prefix=directory.name + "-backup-", dir=directory.parent))
    backup = backup_root / directory.name
    try:
        directory.rename(backup)
    except OSError:
        backup_root.rmdir()
        raise
    try:
        stage.rename(directory)
    except OSError as error:
        try:
            backup.rename(directory)
            backup_root.rmdir()
        except OSError as restore_error:
            raise RuntimeError(f"Unable to restore the original installation. It remains at {backup}.") from restore_error
        raise error
    logger.info("Original installation retained in backup directory %s.", backup)
    return backup


def _migration_failure(error):
    return DatabaseUpgradeError(
        f"Cannot preserve the existing database: {error}. The old installation directory "
        "cannot be used for this upgrade; its contents have not been changed. "
        "A fresh installation elsewhere will not include the old database contents.")


def child_environment():
    """Undo frozen Qt/library settings before launching Java or another frozen app."""
    environment = os.environ.copy()
    for name in ("LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH"):
        original = environment.pop(name + "_ORIG", None)
        if original is not None:
            environment[name] = original
        elif getattr(sys, "frozen", False):
            environment.pop(name, None)
    for name in ("QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH", "QML2_IMPORT_PATH",
                 "SPRING_APPLICATION_JSON", "SPRING_CONFIG_LOCATION", "SPRING_CONFIG_ADDITIONAL_LOCATION"):
        environment.pop(name, None)
    # PyInstaller 6.9+ must unpack independently when its child outlives it.
    environment["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return environment


def validate_java():
    java = shutil.which("java")
    if java is None:
        raise RuntimeError(f"Java {JAVA_MINIMUM} or newer is required. Install Java and add it to PATH.")
    result = subprocess.run([java, "-version"], capture_output=True, text=True,
                            env=child_environment(), timeout=15, check=True)
    match = re.search(r'(?:openjdk|java) version "(\d+)(?:\.(\d+))?', result.stderr + result.stdout)
    if match is None:
        raise RuntimeError("Cannot determine the installed Java version.")
    major = int(match[2] if match[1] == "1" else match[1])
    if major < JAVA_MINIMUM:
        raise RuntimeError(f"Java {JAVA_MINIMUM} or newer is required; found Java {major}.")
    logger.info("Java runtime validation succeeded (major version %s).", major)
    return Path(java).resolve()


def verify_payload(payload):
    payload = Path(payload)
    manifest = json.loads((payload / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("platform") != sys.platform:
        raise ValueError("This installer was built for a different operating system.")
    if manifest.get("architecture") != os.uname().machine:
        raise ValueError("This installer was built for a different processor architecture.")
    if set(manifest.get("sha256", {})) != set(PAYLOAD_FILES):
        raise ValueError("The installer payload manifest is incomplete.")
    for name in PAYLOAD_FILES:
        with (payload / name).open("rb") as source:
            actual = hashlib.file_digest(source, "sha256").hexdigest()
        if actual != manifest["sha256"][name]:
            raise ValueError(f"Installer payload checksum mismatch: {name}")
    return manifest


def extract_source(archive_path, directory):
    with zipfile.ZipFile(archive_path) as archive:
        seen = set()
        for entry in archive.infolist():
            relative = PurePosixPath(entry.filename)
            if (relative.is_absolute() or ".." in relative.parts or "\\" in entry.filename
                    or not relative.parts or entry.filename in seen
                    or (entry.external_attr >> 16) & 0o170000 == 0o120000):
                raise ValueError("Unsafe or duplicate path in embedded client source archive.")
            seen.add(entry.filename)
            target = directory.joinpath(*relative.parts)
            if entry.is_dir():
                target.mkdir(parents=True, exist_ok=True, mode=0o700)
            else:
                target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                with archive.open(entry) as source, target.open("xb") as output:
                    shutil.copyfileobj(source, output)
                target.chmod(0o600)


def extract_executable(archive_path, target):
    """Extract an archive holding exactly one executable named like the target file."""
    with zipfile.ZipFile(archive_path) as archive:
        if archive.namelist() != [target.name]:
            raise ValueError(f"The embedded archive must contain exactly the {target.name} executable.")
        with archive.open(target.name) as source, target.open("xb") as output:
            shutil.copyfileobj(source, output)
    target.chmod(0o700)


def extract_application_bundle(archive_path, directory, name):
    """Extract a macOS .app archived with ditto, keeping the symlinks and signature the bundle relies on."""
    with zipfile.ZipFile(archive_path) as archive:
        for entry in archive.infolist():
            relative = PurePosixPath(entry.filename)
            if (relative.is_absolute() or ".." in relative.parts or "\\" in entry.filename
                    or not relative.parts or relative.parts[0] != name):
                raise ValueError(f"The embedded archive must contain only the {name} application.")
    result = subprocess.run(["ditto", "-x", "-k", str(archive_path), str(directory)],
                            capture_output=True, text=True, timeout=300, check=False)
    if result.returncode:
        raise RuntimeError(f"Unable to extract {name}: {(result.stderr or result.stdout).strip()}")
    bundle = (directory / name).resolve()
    for path in bundle.rglob("*"):
        if path.is_symlink() and not path.resolve().is_relative_to(bundle):
            raise ValueError(f"The embedded {name} contains a link outside the application.")


def extract_server_manager(archive_path, directory):
    if sys.platform == "darwin":
        extract_application_bundle(archive_path, directory, MANAGER_APP)
    else:
        extract_executable(archive_path, directory / MANAGER_EXECUTABLE)


def initialize_database(jar, database, options):
    if database.exists():
        raise FileExistsError("Refusing to initialize an existing database.")
    with zipfile.ZipFile(jar) as archive:
        scripts = [archive.read(f"BOOT-INF/classes/script/init_db_{name}.sql").decode("utf-8")
                   for name in ("create", "load")]
    with closing(sqlite3.connect(database)) as connection, connection:
        # executescript normally commits an existing transaction. Start inside
        # the script so schema, seed and replacement user share one transaction.
        connection.executescript("BEGIN IMMEDIATE;\n" + "\n".join(scripts))
        groups = dict(connection.execute("SELECT name, id FROM PropertyGroup"))
        roles = connection.execute(
            "SELECT id, value FROM Property WHERE groupId = ?", (groups["roles"],)).fetchall()
        admin_roles = [str(role_id) for role_id, value in roles
                       if json.loads(base64.b64decode(value))["superAdmin"]]
        if len(admin_roles) != 1:
            raise ValueError("The bundled SQL must define exactly one super-admin role.")
        connection.execute("DELETE FROM Property WHERE groupId = ?", (groups["users"],))
        if connection.execute("SELECT 1 FROM Property WHERE id = ?", (options.user_id,)).fetchone():
            raise ValueError("That user ID is reserved by a seeded system property. Choose another ID.")
        user = (UserBuilder().with_id(str(options.user_id)).with_first_name(options.first_name.strip())
                .with_last_name(options.last_name.strip())
                .with_password(UserBuilder.hash_password(options.password))
                .with_role_ids(admin_roles).build())
        payload = vars(user).copy()
        payload.pop("id")
        connection.execute("INSERT INTO Property (id, groupId, name, value) VALUES (?, ?, ?, ?)",
                           (options.user_id, groups["users"],
                            f"{user.firstName}.{user.lastName}",
                            base64.b64encode(json.dumps(payload).encode("utf-8")).decode("ascii")))
        count = connection.execute("SELECT COUNT(*) FROM Property WHERE groupId = ?",
                                   (groups["users"],)).fetchone()[0]
        if count != 1:
            raise ValueError("Database initialization did not produce exactly one administrator.")
    database.chmod(0o600)


def write_configuration(directory, final_directory, options, java, previous_client_properties=None):
    """Write the client and server configuration into directory.

    On an upgrade, previous_client_properties is the existing client file. Its other settings and comments are
    kept; only the connection to this server and the server JAR are updated.
    """
    server_properties = options.resolved_server_properties(final_directory)
    managed = {
        "connection": {"host": "127.0.0.1", "port": server_properties["server.port"],
                       "use_encryption": server_properties["useEncryption"],
                       "user_id": str(options.user_id),
                       "user_name": f"{options.first_name.strip()} {options.last_name.strip()}",
                       "password": options.password},
        "server": {"jar_path": str(final_directory / "server.jar")},
    }
    defaults = {
        "system_status": {"refresh_interval_seconds": "15"},
        "messaging": {"poll_interval_seconds": "300"},
        "maintenance": {"chat_room_retention_days": "30"},
        "appearance": {"color_scheme": SYSTEM_COLOR_SCHEME},
        "files": {"download_path": str(final_directory / "downloads")},
        "plugins": {"path": str(final_directory / "client-plugins")},
    }
    properties = directory / CLIENT_PROPERTIES
    if previous_client_properties is not None and previous_client_properties.is_file():
        logger.info("Updating the existing client settings from %s.", previous_client_properties)
        text = update_client_properties(
            previous_client_properties.read_text(encoding="utf-8"), managed, defaults)
        with properties.open("x", encoding="utf-8") as output:
            output.write(text)
    else:
        parser = ConfigParser(interpolation=None)
        parser.read_dict({**managed, **defaults})
        with properties.open("x", encoding="utf-8") as output:
            parser.write(output)
    properties.chmod(0o600)
    # JSON escapes paths and avoids Java .properties backslash/Unicode rules.
    settings = {"spring.datasource.url": f"jdbc:sqlite:{final_directory / DATABASE_NAME}",
                **spring_application_values(server_properties)}
    manifest = {"java": str(java), "port": options.port, "spring": settings}
    (directory / "installation.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (directory / "installation.json").chmod(0o600)
    server_settings = directory / "server.properties"
    server_settings.write_text(
        "".join(f"{key}={value}\n" for key, value in server_properties.items()), encoding="utf-8")
    server_settings.chmod(0o600)


def install(payload, options, progress, expected_upgrade=None):
    options.validate()
    destination, upgrading = installation_destination(options.directory)
    if expected_upgrade is not None and upgrading != expected_upgrade:
        raise RuntimeError("The installation folder changed after review. Review the installation again.")
    destination = destination.parent.resolve() / destination.name
    logger.info("Starting a SubSpace %s.", "upgrade" if upgrading else "fresh installation")
    try:
        progress(5, "Checking embedded files")
        verify_payload(payload)
        java = validate_java()
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".subspace-install-", dir=destination.parent) as temporary:
            stage = Path(temporary) / "installation"
            stage.mkdir(mode=0o700)
            with closing(sqlite3.connect((destination / DATABASE_NAME).as_uri() + "?mode=rw",
                                        uri=True, timeout=1)) if upgrading else nullcontext(None) as source:
                if upgrading:
                    _check_installation_stopped(destination)
                    original_stat = destination.stat()
                    logger.info("Creating a consistent snapshot of the existing database.")
                    try:
                        source.execute("BEGIN IMMEDIATE")
                    except sqlite3.Error as error:
                        if getattr(error, "sqlite_errorcode", 0) & 255 in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                            raise RuntimeError(
                                "The existing database is in use; stop the server before upgrading.") from error
                        raise _migration_failure(error) from error
                    _copy_installation(destination, stage)
                    with closing(sqlite3.connect((destination / DATABASE_NAME).as_uri() + "?mode=ro", uri=True)) as reader, \
                            closing(sqlite3.connect(stage / DATABASE_NAME)) as snapshot:
                        reader.backup(snapshot)
                    (stage / DATABASE_NAME).chmod(0o600)
                    logger.info("Existing database snapshot completed.")
                progress(20, "Installing server and client")
                shutil.copyfile(Path(payload) / "server.jar", stage / "server.jar")
                (stage / "server.jar").chmod(0o600)
                extract_executable(Path(payload) / "client.zip", stage / "SubSpace-client")
                extract_executable(Path(payload) / "theme-builder.zip", stage / "SubSpace-theme-builder")
                extract_server_manager(Path(payload) / "server-manager.zip", stage)
                progress(40, "Extracting client source")
                extract_source(Path(payload) / "ui.zip", stage / "ui")
                if upgrading:
                    progress(60, "Preserving and upgrading the existing database")
                    try:
                        upgrade_database(stage / "server.jar", stage / DATABASE_NAME,
                                         destination / DATABASE_NAME, options)
                    except (DatabaseUpgradeError, sqlite3.Error, ValueError, KeyError, TypeError) as error:
                        raise _migration_failure(error) from error
                    logger.info("Database schema migration and data preservation checks succeeded.")
                else:
                    progress(60, "Creating database and sole super administrator")
                    initialize_database(stage / "server.jar", stage / DATABASE_NAME, options)
                progress(80, "Saving client and server configuration")
                write_configuration(stage, destination, options, java,
                                    destination / CLIENT_PROPERTIES if upgrading else None)
                for name in ("downloads", "client-plugins", "server-plugins", "server-plugin-data", "color_scheme"):
                    (stage / name).mkdir(mode=0o700, exist_ok=True)
                progress(95, "Completing installation")
                if upgrading:
                    _check_installation_stopped(destination)
                    _publish_upgrade(destination, stage, original_stat)
                else:
                    empty_destination(destination)
                    if destination.exists():
                        destination.rmdir()  # Empty only; never recursively delete the selected folder.
                    try:
                        stage.rename(destination)
                    except OSError:
                        if not destination.exists():
                            destination.mkdir(mode=0o700)
                        raise
        progress(100, "Installation complete")
        logger.info("SubSpace installation completed successfully.")
        return destination
    except sqlite3.Error as error:
        logger.exception("SubSpace installation failed.")
        if upgrading:
            raise _migration_failure(error) from error
        raise
    except Exception:
        logger.exception("SubSpace installation failed.")
        raise
