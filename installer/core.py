import base64
from configparser import ConfigParser
from contextlib import closing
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

from controller.data_transfer_objects.user_model import UserBuilder


logger = logging.getLogger(__name__)
JAVA_MINIMUM = 19
DATABASE_NAME = "subspace_db.sqlite"
PAYLOAD_FILES = ("server.jar", "client.zip", "theme-builder.zip", "ui.zip")


@dataclass(frozen=True)
class InstallOptions:
    directory: Path
    user_id: int
    first_name: str
    last_name: str
    password: str = field(repr=False)
    port: int = 1776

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
        empty_destination(self.directory)


def empty_destination(directory):
    directory = Path(directory).expanduser().absolute()
    if any(character in str(directory) for character in "\r\n\0"):
        raise ValueError("The installation folder cannot contain line breaks or NUL characters.")
    if directory.is_symlink():
        raise ValueError("The installation folder cannot be a symbolic link.")
    if directory.exists() and (not directory.is_dir() or any(directory.iterdir())):
        raise FileExistsError("Choose a new or empty folder; existing installations are never overwritten.")
    return directory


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


def write_configuration(directory, final_directory, options, java):
    parser = ConfigParser(interpolation=None)
    parser.read_dict({
        "connection": {"host": "127.0.0.1", "port": str(options.port), "use_encryption": "true",
                       "user_id": str(options.user_id),
                       "user_name": f"{options.first_name.strip()} {options.last_name.strip()}",
                       "password": options.password},
        "server": {"jar_path": str(final_directory / "server.jar")},
        "system_status": {"refresh_interval_seconds": "15"},
        "messaging": {"poll_interval_seconds": "300"},
        "maintenance": {"chat_room_retention_days": "30"},
        "appearance": {"color_scheme": "brown"},
        "files": {"download_path": str(final_directory / "downloads")},
        "plugins": {"path": str(final_directory / "client-plugins")},
    })
    properties = directory / "application.properties"
    with properties.open("x", encoding="utf-8") as output:
        parser.write(output)
    properties.chmod(0o600)
    # JSON escapes paths and avoids Java .properties backslash/Unicode rules.
    settings = {
        "spring.datasource.url": f"jdbc:sqlite:{final_directory / DATABASE_NAME}",
        "server.port": options.port,
        "useEncryption": True,
        "plugins.directory": str(final_directory / "server-plugins"),
        "plugins.data-directory": str(final_directory / "server-plugin-data"),
    }
    manifest = {"java": str(java), "port": options.port, "spring": settings}
    (directory / "installation.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (directory / "installation.json").chmod(0o600)


def install(payload, options, progress):
    options.validate()
    destination = empty_destination(options.directory)
    destination = destination.parent.resolve() / destination.name
    logger.info("Starting a fresh SubSpace installation.")
    try:
        progress(5, "Checking embedded files")
        verify_payload(payload)
        java = validate_java()
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".subspace-install-", dir=destination.parent) as temporary:
            stage = Path(temporary) / "installation"
            stage.mkdir(mode=0o700)
            progress(20, "Installing server and client")
            shutil.copyfile(Path(payload) / "server.jar", stage / "server.jar")
            (stage / "server.jar").chmod(0o600)
            extract_executable(Path(payload) / "client.zip", stage / "SubSpace-client")
            extract_executable(Path(payload) / "theme-builder.zip", stage / "SubSpace-theme-builder")
            progress(40, "Extracting client source")
            extract_source(Path(payload) / "ui.zip", stage / "ui")
            progress(60, "Creating database and sole super administrator")
            initialize_database(stage / "server.jar", stage / DATABASE_NAME, options)
            progress(80, "Saving client and server configuration")
            write_configuration(stage, destination, options, java)
            for name in ("downloads", "client-plugins", "server-plugins", "server-plugin-data", "color_scheme"):
                (stage / name).mkdir(mode=0o700)
            progress(95, "Completing installation")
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
    except Exception:
        logger.exception("SubSpace installation failed.")
        raise
