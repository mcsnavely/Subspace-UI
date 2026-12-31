# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import json
import os
from pathlib import Path
import time
from unittest.mock import Mock

import pytest
from PyQt6 import QtWidgets

from installer.server_properties import PROPERTY_DEFAULTS
from server_manager import runtime as runtime_module
from server_manager.runtime import (
    DEVELOPMENT,
    INSTALLED,
    ServerRuntime,
    ServerTarget,
    default_role,
    find_java,
    hash_password,
    state_directory,
)
from server_manager.ui.dialogs import RoleEditorDialog, UserEditorDialog


def test_server_settings_validate_and_write_only_server_properties(runtime):
    values = runtime.read_properties()
    values.update({
        "logging.level.root": "debug",
        "logging.max-size-bytes": "1024",
        "tosser.maxAgeMillis": "30000",
        "tosser.cleanupIntervalMillis": "5000",
        "server.port": "2888",
        "useEncryption": "false",
    })
    assert runtime.save_properties(values) == values
    assert runtime.properties_path.read_text() == "".join(
        f"{key}={values[key]}\n" for key in PROPERTY_DEFAULTS)
    assert runtime.properties_path.stat().st_mode & 0o777 == 0o600
    assert not any(key.startswith(("spring.datasource.", "spring.jpa.")) for key in values)


@pytest.mark.parametrize(("key", "value"), [
    ("logging.level.root", "verbose"),
    ("logging.max-size-bytes", "0"),
    ("tosser.maxAgeMillis", "0"),
    ("server.port", "65536"),
    ("useEncryption", "sometimes"),
    ("spring.main.allow-bean-definition-overriding", "sometimes"),
    ("subspace.system.name", ""),
    ("spring.datasource.url", "jdbc:sqlite:unexpected.sqlite"),
])
def test_invalid_server_settings_are_rejected_without_writing(runtime, key, value):
    settings = runtime.read_properties()
    settings[key] = value
    with pytest.raises(ValueError):
        runtime.save_properties(settings)
    assert not runtime.properties_path.exists()


def test_settings_allow_recommended_cleanup_interval_within_message_age(runtime):
    settings = runtime.read_properties()
    settings.update({"tosser.maxAgeMillis": "1000", "tosser.cleanupIntervalMillis": "1000"})
    assert runtime.save_properties(settings)["tosser.cleanupIntervalMillis"] == "1000"


def test_user_records_round_trip_assignments_and_password_hash(runtime):
    role = default_role()
    role.update({"name": "Member", "enabled": True})
    runtime.save_role(None, role)
    role_id = runtime.roles()[0]["id"]
    user = {
        "firstName": "Ada",
        "lastName": "Lovelace",
        "passwordHash": hash_password("secret"),
        "ipAddress": "",
        "firstLogIn": "",
        "lastLogIn": "",
        "excludeFromLookup": False,
        "banned": False,
        "blackListed": False,
        "assignedRoleIds": [str(role_id)],
    }
    runtime.save_user(None, user)
    entry = runtime.users()[0]
    assert entry["property_name"] == "Ada.Lovelace"
    assert entry["user"] == user

    updated = dict(entry["user"], banned=True)
    runtime.save_user(entry["id"], updated)
    assert runtime.users()[0]["user"]["banned"]
    runtime.delete_user(entry["id"])
    assert runtime.users() == []


def test_role_records_preserve_permissions_and_delete(runtime):
    role = default_role()
    assert all(role[field] is False for field in ("viewUsers", "chatRooms", "sixDegrees"))
    role.update({"name": "Super Admin", "superAdmin": True, "accessiblePluginIds": ["42", "plugin-a"]})
    runtime.save_role(None, role)
    entry = runtime.roles()[0]
    assert entry["property_name"] == "SuperAdminRole"
    assert entry["role"] == role

    updated = dict(entry["role"], enabled=False)
    runtime.save_role(entry["id"], updated)
    assert runtime.roles()[0]["role"]["enabled"] is False
    runtime.delete_role(entry["id"])
    assert runtime.roles() == []


def test_user_name_duplicates_reject_creation_and_rename(runtime):
    user = {"firstName": "Ada", "lastName": "Lovelace", "passwordHash": "hash"}
    runtime.save_user(None, user)
    ada = runtime.users()[0]
    with pytest.raises(ValueError, match="already exists"):
        runtime.save_user(None, dict(user, firstName=" ada ", lastName="LOVELACE"))
    runtime.save_user(ada["id"], dict(user, banned=True))
    runtime.save_user(None, dict(user, firstName="Grace", lastName="Hopper"))
    grace = next(entry for entry in runtime.users() if entry["id"] != ada["id"])
    with pytest.raises(ValueError, match="already exists"):
        runtime.save_user(grace["id"], user)
    assert len(runtime.users()) == 2
    assert next(entry for entry in runtime.users() if entry["id"] == grace["id"])["user"]["firstName"] == "Grace"


def test_logs_support_full_and_tail_views(runtime):
    (runtime.directory / "server.log").write_text("\n".join(f"line {number}" for number in range(501)))
    assert runtime.logs().splitlines() == [f"line {number}" for number in range(1, 501)]
    assert runtime.logs(full=True).splitlines() == [f"line {number}" for number in range(501)]


def test_user_editor_uses_a_single_form_and_hashes_new_password(qtbot):
    role = {"id": 13, "property_name": "MemberRole", "role": {"name": "Member"}}
    dialog = UserEditorDialog([role])
    qtbot.addWidget(dialog)
    dialog.first_name.setText("Ada")
    dialog.last_name.setText("Lovelace")
    dialog.password.setText("  secret  ")
    dialog.role_checks[0].setChecked(True)
    dialog.accept()
    assert dialog.result() == QtWidgets.QDialog.DialogCode.Accepted
    assert dialog.user["passwordHash"] == hash_password("secret")
    assert dialog.user["assignedRoleIds"] == ["13"]


def test_user_editor_requires_password_for_new_accounts(qtbot):
    dialog = UserEditorDialog([])
    qtbot.addWidget(dialog)
    dialog.first_name.setText("Ada")
    dialog.last_name.setText("Lovelace")
    dialog.accept()
    assert dialog.result() == QtWidgets.QDialog.DialogCode.Rejected
    assert "password is required" in dialog.error.text().lower()


def test_role_editor_captures_permission_flags_and_plugin_ids(qtbot):
    dialog = RoleEditorDialog()
    qtbot.addWidget(dialog)
    dialog.name.setText("Plugin User")
    dialog.permission_checks["viewMessages"].setChecked(True)
    for field in ("viewUsers", "chatRooms", "sixDegrees"):
        assert not dialog.permission_checks[field].isChecked()
        dialog.permission_checks[field].setChecked(True)
        assert dialog.permission_checks[field].text()
    dialog.plugins.setText("1, plugin-a")
    dialog.accept()
    assert dialog.result() == QtWidgets.QDialog.DialogCode.Accepted
    assert dialog.role["enabled"] is True
    assert dialog.role["viewMessages"] is True
    assert all(dialog.role[field] is True for field in ("viewUsers", "chatRooms", "sixDegrees"))
    assert dialog.role["accessiblePluginIds"] == ["1", "plugin-a"]


def test_role_editor_requires_a_name(qtbot):
    dialog = RoleEditorDialog()
    qtbot.addWidget(dialog)
    dialog.accept()
    assert dialog.result() == QtWidgets.QDialog.DialogCode.Rejected
    assert "enter a role name" in dialog.error.text().lower()


def development_project(tmp_path, *jars):
    libs = tmp_path / "SubSpace-Server" / "build" / "libs"
    libs.mkdir(parents=True)
    for offset, name in enumerate(jars):
        jar = libs / name
        jar.write_bytes(name.encode())
        os.utime(jar, (time.time() + offset, time.time() + offset))
    return tmp_path / "SubSpace-Server"


def test_targets_have_stable_keys_names_and_json(tmp_path):
    target = ServerTarget(INSTALLED, tmp_path / "home" / ".." / "home")
    assert target.path == (tmp_path / "home").resolve()
    assert target.key == ServerTarget(INSTALLED, tmp_path / "home").key != ServerTarget(DEVELOPMENT, tmp_path / "home").key
    assert target.name == "home"
    assert ServerTarget(DEVELOPMENT, tmp_path / "project").name == "project (development build)"
    assert ServerTarget.from_json(target.to_json()) == target
    with pytest.raises(ValueError, match="Unknown server kind"):
        ServerTarget("container", tmp_path)


def test_state_directory_is_private_and_per_target(target, manager_home):
    directory = state_directory(target)
    assert directory == manager_home / "servers" / target.key
    assert directory.stat().st_mode & 0o777 == 0o700


def test_development_build_uses_newest_boot_jar_and_build_libs_files(tmp_path):
    project = development_project(tmp_path, "SubSpace-Server-1.jar", "SubSpace-Server-2.jar",
                                  "SubSpace-Server-2-plain.jar")
    runtime = ServerRuntime(ServerTarget(DEVELOPMENT, project))
    libs = (project / "build" / "libs").resolve()
    assert runtime.server_jar == libs / "SubSpace-Server-2.jar"
    assert runtime.properties_path == libs / "application.properties"
    assert runtime.database_path == libs / "subspace_db.sqlite"
    assert runtime.log_path == libs / "server.log"
    assert not runtime.can_open_client
    with pytest.raises(RuntimeError, match="no installed SubSpace client"):
        runtime.open_client()


def test_development_build_without_boot_jar_explains_how_to_build(tmp_path):
    project = development_project(tmp_path, "SubSpace-Server-1-plain.jar")
    with pytest.raises(FileNotFoundError, match="gradlew bootJar"):
        ServerRuntime(ServerTarget(DEVELOPMENT, project)).server_jar


def test_installed_runtime_requires_a_manifest_jar_and_sqlite_database(tmp_path, installed_home):
    with pytest.raises(ValueError, match="installation.json is missing"):
        ServerRuntime(ServerTarget(INSTALLED, tmp_path / "missing"))
    (installed_home / "server.jar").unlink()
    with pytest.raises(FileNotFoundError, match="No installed server jar"):
        ServerRuntime(ServerTarget(INSTALLED, installed_home)).server_jar
    for url in ("jdbc:h2:mem", "jdbc:sqlite::memory:", "jdbc:sqlite:"):
        (installed_home / "installation.json").write_text(json.dumps({"spring": {"spring.datasource.url": url}}))
        with pytest.raises(ValueError, match="SQLite"):
            ServerRuntime(ServerTarget(INSTALLED, installed_home))
    (installed_home / "installation.json").write_text(json.dumps({"spring": []}))
    with pytest.raises(ValueError, match="spring settings"):
        ServerRuntime(ServerTarget(INSTALLED, installed_home))


def test_relative_database_is_resolved_inside_the_runtime_directory(installed_home):
    (installed_home / "installation.json").write_text(json.dumps(
        {"spring": {"spring.datasource.url": "jdbc:sqlite:data/db.sqlite"}}))
    assert ServerRuntime(ServerTarget(INSTALLED, installed_home)).database_path == (
        installed_home / "data" / "db.sqlite").resolve()


def test_environment_merges_settings_and_forces_required_values(runtime, caplog, monkeypatch):
    monkeypatch.setenv("SPRING_CONFIG_LOCATION", "/elsewhere")
    runtime.properties_path.write_text("server.port=2900\nspring.main.allow-bean-definition-overriding=false\n")
    environment = runtime.environment()
    spring = json.loads(environment["SPRING_APPLICATION_JSON"])
    assert spring["server.port"] == "2900"
    assert spring["email.smtp.host"] == "smtp.example.invalid"
    assert spring["spring.datasource.url"] == f"jdbc:sqlite:{runtime.database_path}"
    assert spring["spring.main.allow-bean-definition-overriding"] == "true"
    assert "required value" in caplog.text
    assert environment["SUBSPACE_HOME"] == str(runtime.directory)
    assert "/usr/bin" in environment["PATH"].split(os.pathsep)
    assert "SPRING_CONFIG_LOCATION" not in environment
    assert runtime.port() == 2900


@pytest.mark.parametrize(("text", "message"), [("server.port=0\n", "port is invalid"),
                                               ("server.port=web\n", "port is invalid"),
                                               ("logging.max-size-bytes=0\n", "max-size-bytes")])
def test_invalid_port_and_log_size_are_reported(runtime, text, message):
    runtime.properties_path.write_text(text)
    with pytest.raises(ValueError, match=message):
        runtime.port() if "port" in text else runtime.max_log_size()


def test_boolean_manifest_values_are_lowercased(runtime):
    runtime.settings["spring"]["useEncryption"] = False
    assert runtime.read_properties()["useEncryption"] == "false"


def test_java_comes_from_settings_java_home_or_path(tmp_path, monkeypatch):
    assert find_java("/opt/java") == "/opt/java"
    java_home = tmp_path / "jdk"
    (java_home / "bin").mkdir(parents=True)
    (java_home / "bin" / "java").write_text("")
    monkeypatch.setenv("JAVA_HOME", str(java_home))
    assert find_java() == str(java_home / "bin" / "java")
    monkeypatch.delenv("JAVA_HOME")
    monkeypatch.setattr(runtime_module.shutil, "which", lambda name, path: None)
    assert find_java() == "java"


def test_jar_snapshot_is_a_private_copy_and_detects_concurrent_rebuilds(runtime, tmp_path, monkeypatch):
    snapshot = runtime.snapshot_jar(tmp_path)
    assert snapshot.read_bytes() == b"jar" and snapshot.parent == tmp_path

    def rebuild_during_copy(source, destination):
        Path(destination).write_bytes(b"partial")
        Path(source).write_bytes(b"rebuilt jar")

    monkeypatch.setattr(runtime_module.shutil, "copyfile", rebuild_during_copy)
    with pytest.raises(RuntimeError, match="changed while it was copied"):
        runtime.snapshot_jar(tmp_path)
    assert sorted(path.name for path in tmp_path.glob("server-*.jar")) == [snapshot.name]


def test_database_commands_run_the_server_jar_in_its_directory(runtime):
    runtime.database_path.unlink()
    assert runtime.database_command("--create-db") == "database --create-db"
    assert runtime.database_path.exists()
    with pytest.raises(ValueError, match="Unsupported"):
        runtime.database_command("--drop-db")


def test_failed_server_commands_surface_output(runtime, monkeypatch):
    monkeypatch.setenv("FAKE_JAVA_EXIT", "4")
    with pytest.raises(RuntimeError, match="fake server failed"):
        runtime.run_java(["--load-db"])
    monkeypatch.setattr(runtime_module.subprocess, "run", Mock(side_effect=OSError("no java")))
    with pytest.raises(RuntimeError, match="Unable to run server command: no java"):
        runtime.run_java(["--load-db"])


def test_records_require_an_existing_loaded_database(runtime):
    runtime.database_path.unlink()
    with pytest.raises(ValueError, match="does not exist yet"):
        runtime.users()
    runtime.database_path.write_bytes(b"")
    with pytest.raises(Exception, match="no such table"):
        runtime.roles()


def test_unreadable_records_are_skipped_and_invalid_input_rejected(runtime):
    import sqlite3
    from contextlib import closing
    with closing(sqlite3.connect(runtime.database_path)) as connection, connection:
        connection.execute("INSERT INTO Property (groupId, name, value) VALUES (1, 'bad', 'not json')")
    assert runtime.users() == []
    with pytest.raises(ValueError, match="First and last name"):
        runtime.save_user(None, {"firstName": " ", "lastName": "x", "passwordHash": "h"})
    with pytest.raises(ValueError, match="password is required"):
        runtime.save_user(None, {"firstName": "a", "lastName": "b", "passwordHash": ""})
    with pytest.raises(ValueError, match="Role name"):
        runtime.save_role(None, default_role())
    with closing(sqlite3.connect(runtime.database_path)) as connection, connection:
        connection.execute("DELETE FROM PropertyGroup WHERE name = 'roles'")
    with pytest.raises(ValueError, match="Create and load the database first"):
        runtime.roles()


def test_logs_explain_missing_empty_and_unreadable_logs(runtime, monkeypatch):
    assert "Start the server first" in runtime.logs()
    runtime.log_path.write_text("")
    assert runtime.logs() == "The server log is empty."
    monkeypatch.setattr(Path, "read_text", Mock(side_effect=OSError("denied")))
    with pytest.raises(RuntimeError, match="denied"):
        runtime.logs()


def test_installed_client_opens_detached_without_frozen_runtime(runtime, monkeypatch):
    runtime.client_path.write_text("")
    popen = Mock()
    monkeypatch.setattr(runtime_module.subprocess, "Popen", popen)
    assert runtime.can_open_client
    runtime.open_client()
    assert popen.call_args.args[0] == [str(runtime.client_path)]
    assert popen.call_args.kwargs["cwd"] == runtime.directory
    assert popen.call_args.kwargs["env"]["PYINSTALLER_RESET_ENVIRONMENT"] == "1"
    assert popen.call_args.kwargs["start_new_session"]
