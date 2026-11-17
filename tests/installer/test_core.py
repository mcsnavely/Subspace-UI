import base64
from dataclasses import replace
import json
import logging
from pathlib import Path
import sqlite3
import subprocess
import zipfile

import pytest

from config import load_config
from controller.data_transfer_objects.user_model import UserBuilder
from installer import core
from tests.installer.conftest import refresh_manifest


def test_install_creates_only_admin_and_configures_colocated_server(payload, options, caplog):
    caplog.set_level(logging.INFO)
    progress = []
    destination = core.install(payload, options, lambda value, text: progress.append((value, text)))
    assert destination == options.directory
    with sqlite3.connect(destination / core.DATABASE_NAME) as database:
        users = database.execute("SELECT p.id, p.value FROM Property p JOIN PropertyGroup g ON g.id = p.groupId WHERE g.name = 'users'").fetchall()
        assert len(users) == 1
        assert users[0][0] == options.user_id
        user = json.loads(base64.b64decode(users[0][1]))
        assert user["firstName"] == "Test"
        assert user["lastName"] == "Admin"
        assert user["passwordHash"] == UserBuilder.hash_password(options.password)
        assert user["assignedRoleIds"] == ["9"]
        assert not user["banned"]
        assert not user["blackListed"]
        assert database.execute("SELECT COUNT(*) FROM Member").fetchone()[0] == 0
        assert database.execute("SELECT COUNT(*) FROM RemoteLogin").fetchone()[0] == 0
    config = load_config(destination / "application.properties")
    assert config.user_id == str(options.user_id)
    assert config.user_name == "Test Admin"
    assert config.password == options.password
    assert config.server_jar_path == str(destination / "server.jar")
    assert config.port == options.port
    assert config.host == "127.0.0.1"
    assert config.use_encryption
    assert config.plugin_path == str(destination / "client-plugins")
    settings = json.loads((destination / "installation.json").read_text())
    assert settings["spring"]["spring.datasource.url"] == f"jdbc:sqlite:{destination / core.DATABASE_NAME}"
    assert settings["spring"]["server.port"] == config.port
    assert settings["java"] == "/usr/bin/java"
    assert [value for value, text in progress] == [5, 20, 40, 60, 80, 95, 100]
    assert (destination / "ui" / "utils" / "example.py").is_file()
    assert (destination / "SubSpace-client").stat().st_mode & 0o777 == 0o700
    assert (destination / "SubSpace-theme-builder").read_bytes() == b"mock theme builder"
    assert (destination / "SubSpace-theme-builder").stat().st_mode & 0o777 == 0o700
    assert (destination / "color_scheme").is_dir()
    assert destination.stat().st_mode & 0o777 == 0o700
    for name in ("server.jar", core.DATABASE_NAME, "application.properties", "installation.json"):
        assert (destination / name).stat().st_mode & 0o777 == 0o600
    assert options.password not in caplog.text
    assert options.password not in repr(options)
    assert not list(destination.parent.glob(".subspace-install-*"))


def test_existing_empty_destination_is_supported(payload, options):
    options.directory.mkdir()
    core.install(payload, options, lambda *args: None)
    assert (options.directory / core.DATABASE_NAME).is_file()


@pytest.mark.parametrize("existing", ["database", "file", "symlink"])
def test_refuses_existing_files_and_symlinks(payload, options, existing, tmp_path):
    if existing == "database":
        options.directory.mkdir()
        (options.directory / core.DATABASE_NAME).write_bytes(b"keep this database")
    elif existing == "file":
        options.directory.write_bytes(b"keep this file")
    else:
        target = tmp_path / "empty"
        target.mkdir()
        options.directory.symlink_to(target, target_is_directory=True)
    with pytest.raises((FileExistsError, ValueError)):
        core.install(payload, options, lambda *args: None)
    if existing == "database":
        assert (options.directory / core.DATABASE_NAME).read_bytes() == b"keep this database"
    elif existing == "file":
        assert options.directory.read_bytes() == b"keep this file"
    else:
        assert options.directory.is_symlink()


@pytest.mark.parametrize("changes", [
    {"user_id": 0}, {"user_id": True}, {"user_id": 9223372036854775808},
    {"first_name": ""}, {"last_name": " "}, {"first_name": "Bad\nName"},
    {"password": ""}, {"password": "bad\npassword"}, {"password": "bad\0password"},
    {"password": " secret "},
    {"port": 80}, {"port": 65536}, {"port": True},
])
def test_invalid_options_are_explicit(options, changes):
    with pytest.raises(ValueError):
        replace(options, **changes).validate()


def test_reserved_seed_property_id_fails_without_partial_install(payload, options):
    with pytest.raises(ValueError, match="reserved"):
        core.install(payload, replace(options, user_id=9), lambda *args: None)
    assert not options.directory.exists()
    assert not list(options.directory.parent.glob(".subspace-install-*"))


def test_sql_failure_rolls_back_and_does_not_publish(payload, options):
    with zipfile.ZipFile(payload / "server.jar", "w") as archive:
        archive.writestr("BOOT-INF/classes/script/init_db_create.sql", "CREATE TABLE X (id INTEGER);")
        archive.writestr("BOOT-INF/classes/script/init_db_load.sql", "NOT VALID SQL;")
    refresh_manifest(payload)
    with pytest.raises(sqlite3.DatabaseError):
        core.install(payload, options, lambda *args: None)
    assert not options.directory.exists()
    assert not list(options.directory.parent.glob(".subspace-install-*"))


def test_database_bootstrap_refuses_existing_database(payload, options, tmp_path):
    database = tmp_path / "existing.sqlite"
    database.write_bytes(b"untouched")
    with pytest.raises(FileExistsError):
        core.initialize_database(payload / "server.jar", database, options)
    assert database.read_bytes() == b"untouched"


@pytest.mark.parametrize("role_count", [0, 2])
def test_seed_requires_exactly_one_super_admin_role(payload, options, role_count):
    with zipfile.ZipFile(payload / "server.jar") as archive:
        create = archive.read("BOOT-INF/classes/script/init_db_create.sql")
    role = base64.b64encode(json.dumps({"superAdmin": True}).encode()).decode()
    load = "INSERT INTO PropertyGroup VALUES (4, 'users'), (5, 'roles');"
    for number in range(role_count):
        load += f"INSERT INTO Property VALUES ({number + 1}, 5, 'Role', '{role}');"
    with zipfile.ZipFile(payload / "server.jar", "w") as archive:
        archive.writestr("BOOT-INF/classes/script/init_db_create.sql", create)
        archive.writestr("BOOT-INF/classes/script/init_db_load.sql", load)
    refresh_manifest(payload)
    with pytest.raises(ValueError, match="exactly one"):
        core.install(payload, options, lambda *args: None)
    assert not options.directory.exists()


@pytest.mark.parametrize("failure", ["checksum", "platform", "architecture", "manifest", "missing"])
def test_payload_failures_are_explicit(payload, options, failure):
    manifest = json.loads((payload / "manifest.json").read_text())
    if failure == "checksum":
        (payload / "client.zip").write_bytes(b"tampered")
    elif failure == "missing":
        (payload / "client.zip").unlink()
    elif failure == "manifest":
        manifest["sha256"].pop("client.zip")
    else:
        manifest[failure] = "unsupported"
    (payload / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises((ValueError, FileNotFoundError)):
        core.install(payload, options, lambda *args: None)
    assert not options.directory.exists()


@pytest.mark.parametrize("name", ["../outside", "/absolute", "bad\\path"])
def test_source_archive_cannot_escape_installation(payload, options, name):
    with zipfile.ZipFile(payload / "ui.zip", "w") as archive:
        archive.writestr(name, "bad")
    refresh_manifest(payload)
    with pytest.raises(ValueError, match="Unsafe"):
        core.install(payload, options, lambda *args: None)
    assert not options.directory.exists()


@pytest.mark.parametrize("archive_name", ["client.zip", "theme-builder.zip"])
def test_executable_archives_must_contain_exactly_one_expected_executable(payload, options, archive_name):
    with zipfile.ZipFile(payload / archive_name, "w") as archive:
        archive.writestr("../outside", b"bad")
    refresh_manifest(payload)
    with pytest.raises(ValueError, match="exactly"):
        core.install(payload, options, lambda *args: None)
    assert not options.directory.exists()


def test_source_directory_entries_are_supported(payload, options):
    with zipfile.ZipFile(payload / "ui.zip", "w") as archive:
        archive.writestr("utils/", b"")
        archive.writestr("utils/example.py", "value = 1")
    refresh_manifest(payload)
    core.install(payload, options, lambda *args: None)
    assert (options.directory / "ui" / "utils" / "example.py").read_text() == "value = 1"


def test_publication_failure_restores_empty_destination(payload, options, monkeypatch):
    original = Path.rename

    def fail(stage, target):
        if stage.name == "installation":
            raise OSError("publication failed")
        return original(stage, target)

    monkeypatch.setattr(Path, "rename", fail)
    options.directory.mkdir()
    with pytest.raises(OSError, match="publication"):
        core.install(payload, options, lambda *args: None)
    assert options.directory.is_dir()
    assert not list(options.directory.iterdir())


def test_invalid_folder_characters_are_rejected(tmp_path):
    with pytest.raises(ValueError, match="line breaks"):
        core.empty_destination(tmp_path / "bad\nfolder")


def test_symlink_archive_entries_are_rejected(payload, options):
    with zipfile.ZipFile(payload / "ui.zip", "w") as archive:
        entry = zipfile.ZipInfo("link")
        entry.external_attr = (0o120777 << 16)
        archive.writestr(entry, "/outside")
    refresh_manifest(payload)
    with pytest.raises(ValueError, match="Unsafe"):
        core.install(payload, options, lambda *args: None)


def test_configuration_failure_cleans_only_owned_staging_directory(payload, options, monkeypatch):
    options.directory.mkdir()
    unrelated = options.directory.parent / "unrelated"
    unrelated.write_text("keep")

    def fail(*args):
        raise OSError("disk full")

    monkeypatch.setattr(core, "write_configuration", fail)
    with pytest.raises(OSError, match="disk full"):
        core.install(payload, options, lambda *args: None)
    assert list(options.directory.iterdir()) == []
    assert unrelated.read_text() == "keep"
    assert not list(options.directory.parent.glob(".subspace-install-*"))


def test_destination_changed_during_install_is_preserved(payload, options):
    def progress(value, text):
        if value == 95:
            options.directory.mkdir()
            (options.directory / "new-file").write_text("keep")

    with pytest.raises(FileExistsError):
        core.install(payload, options, progress)
    assert (options.directory / "new-file").read_text() == "keep"
    assert not (options.directory / core.DATABASE_NAME).exists()


@pytest.mark.parametrize("version,major", [
    ('openjdk version "19.0.1"', 19), ('java version "23.0.1"', 23),
    ('openjdk version "25-ea"', 25),
])
def test_java_version_validation(monkeypatch, version, major):
    monkeypatch.setattr(core.shutil, "which", lambda name: "/usr/bin/java")
    monkeypatch.setattr(core.subprocess, "run", lambda *args, **kwargs:
                        subprocess.CompletedProcess(args, 0, stdout="", stderr=version))
    assert core.validate_java() == Path("/usr/bin/java").resolve()


@pytest.mark.parametrize("version", ['java version "1.8.0"', 'openjdk version "17.0.1"', "unknown"])
def test_incompatible_java_is_rejected(monkeypatch, version):
    monkeypatch.setattr(core.shutil, "which", lambda name: "/usr/bin/java")
    monkeypatch.setattr(core.subprocess, "run", lambda *args, **kwargs:
                        subprocess.CompletedProcess(args, 0, stdout="", stderr=version))
    with pytest.raises(RuntimeError):
        core.validate_java()


def test_missing_java_is_rejected(monkeypatch):
    monkeypatch.setattr(core.shutil, "which", lambda name: None)
    with pytest.raises(RuntimeError, match="PATH"):
        core.validate_java()


def test_external_process_environment_is_sanitized(monkeypatch):
    monkeypatch.setattr(core.sys, "frozen", True, raising=False)
    monkeypatch.setenv("LD_LIBRARY_PATH", "/frozen")
    monkeypatch.setenv("LD_LIBRARY_PATH_ORIG", "/original")
    monkeypatch.setenv("DYLD_LIBRARY_PATH", "/frozen")
    monkeypatch.setenv("QT_PLUGIN_PATH", "/frozen/qt")
    monkeypatch.setenv("SPRING_APPLICATION_JSON", '{"server.port":1}')
    result = core.child_environment()
    assert result["LD_LIBRARY_PATH"] == "/original"
    assert "DYLD_LIBRARY_PATH" not in result
    assert "QT_PLUGIN_PATH" not in result
    assert "SPRING_APPLICATION_JSON" not in result
    assert result["PYINSTALLER_RESET_ENVIRONMENT"] == "1"
