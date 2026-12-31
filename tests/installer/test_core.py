# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
from contextlib import closing
from dataclasses import replace
import json
import logging
from pathlib import Path
import sqlite3
import subprocess
import sys
import zipfile

import pytest

from config import load_config
from controller.data_transfer_objects.user_model import UserBuilder
from installer import core
from installer.server_properties import PROPERTY_DEFAULTS, validate_server_properties
from tests.installer.conftest import refresh_manifest


def test_install_creates_only_admin_and_configures_colocated_server(payload, options, caplog):
    caplog.set_level(logging.INFO)
    progress = []
    destination = core.install(payload, options, lambda value, text: progress.append((value, text)))
    assert destination == options.directory
    with closing(sqlite3.connect(destination / core.DATABASE_NAME)) as database:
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
    assert "\n[appearance]\ncolor_scheme = system\n" in (destination / "application.properties").read_text()
    settings = json.loads((destination / "installation.json").read_text())
    assert settings["spring"]["spring.datasource.url"] == f"jdbc:sqlite:{destination / core.DATABASE_NAME}"
    assert settings["spring"]["server.port"] == config.port
    server_properties = dict(
        line.split("=", 1) for line in (destination / "server.properties").read_text().splitlines())
    assert set(server_properties) == set(PROPERTY_DEFAULTS)
    assert server_properties["logging.level.root"] == "warn"
    assert server_properties["useEncryption"] == str(config.use_encryption).lower()
    assert not any(key.startswith(("spring.datasource.", "spring.jpa.")) for key in server_properties)
    assert all(key in settings["spring"] for key in PROPERTY_DEFAULTS)
    assert server_properties["plugins.directory"] == str(destination / "server-plugins")
    assert server_properties["plugins.data-directory"] == str(destination / "server-plugin-data")
    assert settings["java"] == "/usr/bin/java"
    assert [value for value, text in progress] == [5, 20, 40, 60, 80, 95, 100]
    assert (destination / "ui" / "utils" / "example.py").is_file()
    assert (destination / "SubSpace-client").stat().st_mode & 0o777 == 0o700
    assert (destination / "SubSpace-theme-builder").read_bytes() == b"mock theme builder"
    assert (destination / "SubSpace-theme-builder").stat().st_mode & 0o777 == 0o700
    if sys.platform == "darwin":
        assert (destination / core.MANAGER_APP / "Contents" / "MacOS" / "SubSpace Server").is_file()
    else:
        assert (destination / core.MANAGER_EXECUTABLE).read_bytes() == b"mock server manager"
    assert (destination / "color_scheme").is_dir()
    assert destination.stat().st_mode & 0o777 == 0o700
    for name in ("server.jar", core.DATABASE_NAME, "application.properties", "installation.json",
                 "server.properties"):
        assert (destination / name).stat().st_mode & 0o777 == 0o600
    assert options.password not in caplog.text
    assert options.password not in repr(options)
    assert not list(destination.parent.glob(".subspace-install-*"))


def test_existing_empty_destination_is_supported(payload, options):
    options.directory.mkdir()
    core.install(payload, options, lambda *args: None)
    assert (options.directory / core.DATABASE_NAME).is_file()


def test_upgrade_preserves_database_and_files_and_adds_schema(payload, options):
    core.install(payload, options, lambda *args: None)
    database_path = options.directory / core.DATABASE_NAME
    with closing(sqlite3.connect(database_path)) as database, database:
        database.execute("INSERT INTO Member VALUES (42, 1000)")
        database.execute("CREATE TABLE PluginData (id INTEGER PRIMARY KEY, value TEXT)")
        database.execute("INSERT INTO PluginData VALUES (1, 'keep')")
        database.execute("INSERT INTO Property VALUES (1001, 4, 'Other.User', 'e30=')")
    (options.directory / "downloads" / "keep.txt").write_text("keep")
    (options.directory / "server-plugins" / "keep.jar").write_text("plugin")
    with zipfile.ZipFile(payload / "server.jar") as archive:
        create = archive.read("BOOT-INF/classes/script/init_db_create.sql").decode()
        load = archive.read("BOOT-INF/classes/script/init_db_load.sql")
    create = create.replace("userId INTEGER);", "userId INTEGER, note TEXT DEFAULT 'new');", 1)
    create += "\nCREATE TABLE NewFeature (id INTEGER PRIMARY KEY, data TEXT);"
    with zipfile.ZipFile(payload / "server.jar", "w") as archive:
        archive.writestr("BOOT-INF/classes/script/init_db_create.sql", create)
        archive.writestr("BOOT-INF/classes/script/init_db_load.sql", load)
    refresh_manifest(payload)
    updated = replace(options, first_name="Updated", password="new-secret",
                      server_properties={**options.server_properties, "subspace.system.name": "Upgraded"})
    core.install(payload, updated, lambda *args: None)

    backups = list(options.directory.parent.glob(options.directory.name + "-backup-*/" + options.directory.name))
    assert len(backups) == 1
    with closing(sqlite3.connect(database_path)) as database, \
            closing(sqlite3.connect(backups[0] / core.DATABASE_NAME)) as old:
        assert database.execute("SELECT id, userId, note FROM Member").fetchall() == [(42, 1000, "new")]
        assert old.execute("SELECT * FROM Member").fetchall() == [(42, 1000)]
        assert database.execute("SELECT * FROM PluginData").fetchall() == [(1, "keep")]
        assert database.execute("SELECT * FROM NewFeature").fetchall() == []
        assert database.execute("SELECT value FROM Property WHERE id = 1001").fetchone()[0] == "e30="
        user = json.loads(base64.b64decode(database.execute(
            "SELECT value FROM Property WHERE id = 1000").fetchone()[0]))
        assert user["firstName"] == "Updated"
        assert user["passwordHash"] == UserBuilder.hash_password("new-secret")
        original_user = json.loads(base64.b64decode(old.execute(
            "SELECT value FROM Property WHERE id = 1000").fetchone()[0]))
        assert original_user["firstName"] == "Test"
    assert (options.directory / "downloads" / "keep.txt").read_text() == "keep"
    assert (options.directory / "server-plugins" / "keep.jar").read_text() == "plugin"
    assert load_config(options.directory / "application.properties").password == "new-secret"
    assert "subspace.system.name=Upgraded" in (options.directory / "server.properties").read_text()


def test_upgrade_preserves_committed_data_in_sqlite_wal(payload, options):
    import sys

    core.install(payload, options, lambda *args: None)
    database_path = options.directory / core.DATABASE_NAME
    subprocess.run([
        sys.executable, "-c",
        "import os, sqlite3, sys; db = sqlite3.connect(sys.argv[1]); "
        "db.execute('PRAGMA journal_mode=WAL'); db.execute('INSERT INTO Member VALUES (42, 1000)'); "
        "db.commit(); os._exit(0)",
        str(database_path),
    ], check=True)
    assert Path(str(database_path) + "-wal").exists()
    core.install(payload, options, lambda *args: None)
    backup, = options.directory.parent.glob(options.directory.name + "-backup-*/" + options.directory.name)
    with closing(sqlite3.connect(database_path)) as database, \
            closing(sqlite3.connect(backup / core.DATABASE_NAME)) as old:
        assert database.execute("SELECT * FROM Member").fetchall() == [(42, 1000)]
        assert old.execute("SELECT * FROM Member").fetchall() == [(42, 1000)]


def test_incompatible_upgrade_leaves_original_installation_intact(payload, options):
    core.install(payload, options, lambda *args: None)
    database = options.directory / core.DATABASE_NAME
    original_database = database.read_bytes()
    original_jar = (options.directory / "server.jar").read_bytes()
    with zipfile.ZipFile(payload / "server.jar") as archive:
        create = archive.read("BOOT-INF/classes/script/init_db_create.sql").decode()
        load = archive.read("BOOT-INF/classes/script/init_db_load.sql")
    create = create.replace("id INTEGER PRIMARY KEY, userId INTEGER);", "id INTEGER PRIMARY KEY);", 1)
    with zipfile.ZipFile(payload / "server.jar", "w") as archive:
        archive.writestr("BOOT-INF/classes/script/init_db_create.sql", create)
        archive.writestr("BOOT-INF/classes/script/init_db_load.sql", load)
    refresh_manifest(payload)
    with pytest.raises(core.DatabaseUpgradeError, match="cannot be used.*old database contents"):
        core.install(payload, options, lambda *args: None)
    assert database.read_bytes() == original_database
    assert (options.directory / "server.jar").read_bytes() == original_jar
    assert not list(options.directory.parent.glob(options.directory.name + "-backup-*"))


def test_upgrade_can_add_super_admin_without_removing_existing_users(payload, options):
    core.install(payload, options, lambda *args: None)
    core.install(payload, replace(options, user_id=1002, first_name="New"), lambda *args: None)
    with closing(sqlite3.connect(options.directory / core.DATABASE_NAME)) as database:
        assert database.execute("SELECT id FROM Property WHERE groupId = 4 ORDER BY id").fetchall() == [
            (1000,), (1002,)]


def test_upgrade_rejects_non_admin_id_without_changing_original(payload, options):
    core.install(payload, options, lambda *args: None)
    database_path = options.directory / core.DATABASE_NAME
    with closing(sqlite3.connect(database_path)) as database, database:
        database.execute("INSERT INTO Property VALUES (1002, 4, 'Other.User', ?)",
                         (base64.b64encode(json.dumps({"assignedRoleIds": []}).encode()).decode(),))
    before = database_path.read_bytes()
    with pytest.raises(core.DatabaseUpgradeError, match="not a super administrator"):
        core.install(payload, replace(options, user_id=1002), lambda *args: None)
    assert database_path.read_bytes() == before


def test_upgrade_rejects_duplicate_administrator_name(payload, options):
    core.install(payload, options, lambda *args: None)
    database_path = options.directory / core.DATABASE_NAME
    with closing(sqlite3.connect(database_path)) as database, database:
        database.execute("INSERT INTO Property VALUES (1002, 4, 'Other.User', 'e30=')")
    before = database_path.read_bytes()
    with pytest.raises(core.DatabaseUpgradeError, match="name belongs to another user"):
        core.install(payload, replace(options, first_name="other", last_name="user"), lambda *args: None)
    assert database_path.read_bytes() == before


def test_upgrade_rejects_disabled_super_admin_role(payload, options):
    core.install(payload, options, lambda *args: None)
    database_path = options.directory / core.DATABASE_NAME
    with closing(sqlite3.connect(database_path)) as database, database:
        role = base64.b64encode(json.dumps({"superAdmin": True, "enabled": False}).encode()).decode()
        database.execute("UPDATE Property SET value = ? WHERE id = 9", (role,))
    before = database_path.read_bytes()
    with pytest.raises(core.DatabaseUpgradeError, match="no enabled super-administrator"):
        core.install(payload, options, lambda *args: None)
    assert database_path.read_bytes() == before


def test_upgrade_rejects_triggers_that_change_other_data(payload, options):
    core.install(payload, options, lambda *args: None)
    database_path = options.directory / core.DATABASE_NAME
    with closing(sqlite3.connect(database_path)) as database, database:
        database.execute("INSERT INTO Member VALUES (42, 1000)")
        database.execute("CREATE TRIGGER delete_members AFTER UPDATE ON Property "
                         "BEGIN DELETE FROM Member; END")
    before = database_path.read_bytes()
    with pytest.raises(core.DatabaseUpgradeError, match="Existing data in table Member"):
        core.install(payload, options, lambda *args: None)
    assert database_path.read_bytes() == before


def test_upgrade_rejects_required_new_column_without_a_value(payload, options):
    core.install(payload, options, lambda *args: None)
    database_path = options.directory / core.DATABASE_NAME
    with closing(sqlite3.connect(database_path)) as database, database:
        database.execute("INSERT INTO Member VALUES (42, 1000)")
    before = database_path.read_bytes()
    with zipfile.ZipFile(payload / "server.jar") as archive:
        create = archive.read("BOOT-INF/classes/script/init_db_create.sql").decode()
        load = archive.read("BOOT-INF/classes/script/init_db_load.sql")
    create = create.replace("userId INTEGER);", "userId INTEGER, required TEXT NOT NULL);", 1)
    with zipfile.ZipFile(payload / "server.jar", "w") as archive:
        archive.writestr("BOOT-INF/classes/script/init_db_create.sql", create)
        archive.writestr("BOOT-INF/classes/script/init_db_load.sql", load)
    refresh_manifest(payload)
    with pytest.raises(core.DatabaseUpgradeError, match="cannot be used"):
        core.install(payload, options, lambda *args: None)
    assert database_path.read_bytes() == before


@pytest.mark.parametrize(("change", "error"), [
    ("type", "incompatible column definitions"),
    ("constraint", "unsupported new constraints"),
    ("index", "incompatible definition"),
])
def test_upgrade_rejects_unverified_schema_changes(payload, options, change, error):
    core.install(payload, options, lambda *args: None)
    database_path = options.directory / core.DATABASE_NAME
    with closing(sqlite3.connect(database_path)) as database, database:
        database.execute("INSERT INTO Member VALUES (42, 1000)")
        if change == "index":
            database.execute("CREATE INDEX member_index ON Member(userId)")
    before = database_path.read_bytes()
    with zipfile.ZipFile(payload / "server.jar") as archive:
        create = archive.read("BOOT-INF/classes/script/init_db_create.sql").decode()
        load = archive.read("BOOT-INF/classes/script/init_db_load.sql")
    if change == "type":
        create = create.replace("userId INTEGER);", "userId TEXT);", 1)
    elif change == "constraint":
        create = create.replace("userId INTEGER);", "userId INTEGER, CHECK(userId > 0));", 1)
    else:
        create += "\nCREATE INDEX member_index ON Member(id);"
    with zipfile.ZipFile(payload / "server.jar", "w") as archive:
        archive.writestr("BOOT-INF/classes/script/init_db_create.sql", create)
        archive.writestr("BOOT-INF/classes/script/init_db_load.sql", load)
    refresh_manifest(payload)
    with pytest.raises(core.DatabaseUpgradeError, match=error):
        core.install(payload, options, lambda *args: None)
    assert database_path.read_bytes() == before


def test_upgrade_rejects_existing_foreign_key_violations(payload, options):
    core.install(payload, options, lambda *args: None)
    database_path = options.directory / core.DATABASE_NAME
    with closing(sqlite3.connect(database_path)) as database, database:
        database.execute("CREATE TABLE PluginData (memberId INTEGER REFERENCES Member(id))")
        database.execute("INSERT INTO PluginData VALUES (1234)")
    before = database_path.read_bytes()
    with pytest.raises(core.DatabaseUpgradeError, match="invalid foreign keys"):
        core.install(payload, options, lambda *args: None)
    assert database_path.read_bytes() == before


def test_upgrade_refuses_corrupt_database_without_replacing_installation(payload, options):
    core.install(payload, options, lambda *args: None)
    database_path = options.directory / core.DATABASE_NAME
    database_path.write_bytes(b"not a database")
    with pytest.raises(core.DatabaseUpgradeError, match="cannot be used.*old database contents"):
        core.install(payload, options, lambda *args: None)
    assert database_path.read_bytes() == b"not a database"


def test_upgrade_preserves_custom_permissions_and_adds_missing_catalog_entries(payload, options):
    with zipfile.ZipFile(payload / "server.jar") as archive:
        create = archive.read("BOOT-INF/classes/script/init_db_create.sql").decode()
        load = archive.read("BOOT-INF/classes/script/init_db_load.sql").decode()
    create += ("\nCREATE TABLE RoleFieldMapping (id INTEGER PRIMARY KEY, component TEXT, "
               "action TEXT, fieldName TEXT);"
               "\nCREATE TABLE AvailableServices (id INTEGER PRIMARY KEY, componentName TEXT, "
               "targetAction TEXT, description TEXT);")
    load += ("\nINSERT INTO RoleFieldMapping VALUES (1, 'Chat', 'READ', 'Custom');"
             "\nINSERT INTO AvailableServices VALUES (1, 'Chat', 'READ', 'Custom description');")
    with zipfile.ZipFile(payload / "server.jar", "w") as archive:
        archive.writestr("BOOT-INF/classes/script/init_db_create.sql", create)
        archive.writestr("BOOT-INF/classes/script/init_db_load.sql", load)
    refresh_manifest(payload)
    core.install(payload, options, lambda *args: None)
    load = load.replace("'Custom'", "'Default'").replace("'Custom description'", "'New description'")
    load += ("\nINSERT INTO RoleFieldMapping VALUES (2, 'Chat', 'WRITE', 'Post');"
             "\nINSERT INTO AvailableServices VALUES (2, 'Chat', 'WRITE', 'Write');")
    with zipfile.ZipFile(payload / "server.jar", "w") as archive:
        archive.writestr("BOOT-INF/classes/script/init_db_create.sql", create)
        archive.writestr("BOOT-INF/classes/script/init_db_load.sql", load)
    refresh_manifest(payload)
    core.install(payload, options, lambda *args: None)
    with closing(sqlite3.connect(options.directory / core.DATABASE_NAME)) as database:
        assert database.execute("SELECT action, fieldName FROM RoleFieldMapping ORDER BY id").fetchall() == [
            ("READ", "Custom"), ("WRITE", "Post")]
        assert database.execute("SELECT targetAction, description FROM AvailableServices ORDER BY id").fetchall() == [
            ("READ", "Custom description"), ("WRITE", "Write")]


def test_upgrade_publication_failure_restores_original(payload, options, monkeypatch):
    core.install(payload, options, lambda *args: None)
    database_path = options.directory / core.DATABASE_NAME
    original = database_path.read_bytes()
    rename = Path.rename

    def fail(stage, target):
        if stage.name == "installation" and target == options.directory:
            raise OSError("publication failed")
        return rename(stage, target)

    monkeypatch.setattr(Path, "rename", fail)
    with pytest.raises(OSError, match="publication failed"):
        core.install(payload, options, lambda *args: None)
    assert database_path.read_bytes() == original
    assert not list(options.directory.parent.glob(options.directory.name + "-backup-*"))


def test_upgrade_refuses_running_server(payload, options):
    import os

    core.install(payload, options, lambda *args: None)
    (options.directory / "server.pid").write_text(str(os.getpid()))
    original = (options.directory / core.DATABASE_NAME).read_bytes()
    with pytest.raises(RuntimeError, match="Stop the existing server"):
        core.install(payload, options, lambda *args: None)
    assert (options.directory / core.DATABASE_NAME).read_bytes() == original


def test_upgrade_refuses_other_process_using_database(payload, options, monkeypatch):
    core.install(payload, options, lambda *args: None)
    original = (options.directory / core.DATABASE_NAME).read_bytes()
    monkeypatch.setattr(core.subprocess, "run",
                        lambda *args, **kwargs: subprocess.CompletedProcess(args, 0, "99999999\n", ""))
    with pytest.raises(RuntimeError, match="close other programs"):
        core.install(payload, options, lambda *args: None)
    assert (options.directory / core.DATABASE_NAME).read_bytes() == original


def test_upgrade_refuses_locked_database_even_when_process_check_passes(payload, options):
    core.install(payload, options, lambda *args: None)
    database_path = options.directory / core.DATABASE_NAME
    with closing(sqlite3.connect(database_path)) as database:
        database.execute("BEGIN IMMEDIATE")
        with pytest.raises(RuntimeError, match="database is in use"):
            core.install(payload, options, lambda *args: None)
        database.rollback()
    assert database_path.is_file()
    assert not list(options.directory.parent.glob(options.directory.name + "-backup-*"))


@pytest.mark.parametrize("url", [
    "jdbc:sqlite::memory:", "jdbc:sqlite:file:elsewhere", "jdbc:sqlite:../other.sqlite",
    "jdbc:postgresql://localhost/other",
])
def test_upgrade_rejects_non_colocated_database(payload, options, url):
    core.install(payload, options, lambda *args: None)
    manifest = options.directory / "installation.json"
    settings = json.loads(manifest.read_text())
    settings["spring"]["spring.datasource.url"] = url
    manifest.write_text(json.dumps(settings))
    with pytest.raises(ValueError, match="database location cannot be verified"):
        core.install(payload, options, lambda *args: None)
    assert (options.directory / core.DATABASE_NAME).is_file()


def test_upgrade_keeps_backup_if_original_cannot_be_restored(payload, options, monkeypatch):
    core.install(payload, options, lambda *args: None)
    before = (options.directory / core.DATABASE_NAME).read_bytes()
    rename = Path.rename

    def fail(source, target):
        if target == options.directory:
            raise OSError("publication or restoration failed")
        return rename(source, target)

    monkeypatch.setattr(Path, "rename", fail)
    with pytest.raises(RuntimeError, match="Unable to restore the original installation"):
        core.install(payload, options, lambda *args: None)
    backup, = options.directory.parent.glob(options.directory.name + "-backup-*/" + options.directory.name)
    assert (backup / core.DATABASE_NAME).read_bytes() == before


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


@pytest.mark.parametrize("existing", [False, True])
def test_install_rejects_destination_mode_changed_since_review(payload, options, existing):
    if existing:
        core.install(payload, options, lambda *args: None)
        database_path = options.directory / core.DATABASE_NAME
        before = database_path.read_bytes()
    with pytest.raises(RuntimeError, match="changed after review"):
        core.install(payload, options, lambda *args: None, expected_upgrade=not existing)
    if existing:
        assert database_path.read_bytes() == before
    else:
        assert not options.directory.exists()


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


def test_install_options_keep_the_server_port_and_client_connection_in_sync(options):
    with pytest.raises(ValueError, match="match the client connection port"):
        replace(options, server_properties={"server.port": "2888"}).validate()


def test_install_options_reject_database_properties_in_the_server_settings(options):
    with pytest.raises(ValueError, match="Unsupported server property"):
        replace(options, server_properties={"spring.datasource.url": "jdbc:sqlite:other.sqlite"}).validate()


@pytest.mark.parametrize("key", [
    "email.smtp.host", "email.smtp.port", "email.smtp.username", "email.smtp.password",
])
def test_email_server_settings_are_required(key):
    from installer.server_properties import default_server_properties

    properties = default_server_properties()
    properties.update({
        "email.smtp.host": "smtp.example.invalid",
        "email.smtp.port": "587",
        "email.smtp.username": "installer-test@example.invalid",
        "email.smtp.password": "installer-test-password",
    })
    properties[key] = ""
    with pytest.raises(ValueError, match=key):
        validate_server_properties(properties)


def test_email_smtp_port_must_be_valid(options):
    with pytest.raises(ValueError, match="email.smtp.port"):
        replace(options, server_properties={
            **options.server_properties, "email.smtp.port": "65536"}).validate()


def test_bean_definition_overriding_is_always_enabled(options):
    properties = replace(options, server_properties={
        **options.server_properties, "spring.main.allow-bean-definition-overriding": "false",
    }).resolved_server_properties()
    assert properties["spring.main.allow-bean-definition-overriding"] == "true"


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


@pytest.mark.skipif(sys.platform != "darwin", reason="The menu-bar app is a .app bundle only on macOS.")
@pytest.mark.parametrize("name", ["Other.app/Contents/Info.plist", "../SubSpace Server.app/x",
                                  "SubSpace Server.app/../../x"])
def test_menu_bar_app_archive_must_contain_only_the_application(payload, options, name):
    with zipfile.ZipFile(payload / "server-manager.zip", "w") as archive:
        archive.writestr(name, b"bad")
    refresh_manifest(payload)
    with pytest.raises(ValueError, match="only the SubSpace Server.app"):
        core.install(payload, options, lambda *args: None)
    assert not options.directory.exists()


@pytest.mark.skipif(sys.platform != "darwin", reason="The menu-bar app is a .app bundle only on macOS.")
def test_menu_bar_app_links_cannot_leave_the_application(payload, options):
    with zipfile.ZipFile(payload / "server-manager.zip", "w") as archive:
        entry = zipfile.ZipInfo(f"{core.MANAGER_APP}/Contents/Frameworks/escape")
        entry.external_attr = (0o120777 << 16)
        entry.create_system = 3
        archive.writestr(entry, "/etc")
    refresh_manifest(payload)
    with pytest.raises(ValueError, match="link outside"):
        core.install(payload, options, lambda *args: None)
    assert not options.directory.exists()


def test_menu_bar_app_extraction_failure_is_reported(tmp_path, monkeypatch):
    archive_path = tmp_path / "manager.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr(f"{core.MANAGER_APP}/Contents/Info.plist", b"<plist/>")
    monkeypatch.setattr(core.subprocess, "run", lambda *args, **kwargs:
                        core.subprocess.CompletedProcess(args, 1, "", "ditto: damaged archive"))
    with pytest.raises(RuntimeError, match="damaged archive"):
        core.extract_application_bundle(archive_path, tmp_path, core.MANAGER_APP)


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


def test_upgrade_keeps_the_existing_client_settings(payload, options):
    core.install(payload, options, lambda *args: None)
    client = options.directory / "application.properties"
    text = client.read_text().replace("color_scheme = system", "color_scheme = cyberpunk")
    client.write_text("# keep this note\n" + text.replace("poll_interval_seconds = 300", "poll_interval_seconds = 45"))

    core.install(payload, replace(options, password="new-secret", server_properties={
        **options.server_properties, "useEncryption": "false"}), lambda *args: None)

    upgraded = client.read_text()
    assert upgraded.startswith("# keep this note\n")
    config = load_config(client)
    assert (config.color_scheme, config.message_poll_interval_seconds) == ("cyberpunk", 45)
    assert (config.password, config.use_encryption) == ("new-secret", False)
    assert client.stat().st_mode & 0o777 == 0o600
