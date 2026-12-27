import base64
import json
import sqlite3

import pytest
from PyQt6 import QtWidgets

from installer.runtime_manager import RuntimeManager, default_role, hash_password
from installer.server_properties import PROPERTY_DEFAULTS
from installer.runtime_ui import RoleEditorDialog, UserEditorDialog


@pytest.fixture
def runtime(tmp_path):
    settings = {
        "java": "/usr/bin/java",
        "spring": {
            "server.port": 1776,
            "spring.datasource.url": f"jdbc:sqlite:{tmp_path / 'subspace_db.sqlite'}",
            "email.smtp.host": "smtp.example.invalid",
            "email.smtp.port": "587",
            "email.smtp.username": "installer-test@example.invalid",
            "email.smtp.password": "installer-test-password",
        },
    }
    (tmp_path / "installation.json").write_text(json.dumps(settings))
    with sqlite3.connect(tmp_path / "subspace_db.sqlite") as connection:
        connection.executescript("""
            CREATE TABLE PropertyGroup (id INTEGER PRIMARY KEY, name TEXT);
            CREATE TABLE Property (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                groupId INTEGER,
                name TEXT,
                value TEXT
            );
            INSERT INTO PropertyGroup VALUES (1, 'users'), (2, 'roles');
        """)
    return RuntimeManager(tmp_path)


def decode(value):
    return json.loads(base64.b64decode(value).decode("utf-8"))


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


def test_launcher_exposes_management_screens_without_manual_refresh(qtbot, runtime, monkeypatch):
    from installer import wizard

    monkeypatch.setattr(wizard, "start_client", lambda directory: None)
    launcher = wizard.ServerLauncher(runtime.directory)
    qtbot.addWidget(launcher)
    assert [launcher.tabs.tabText(index) for index in range(launcher.tabs.count())] == [
        "Overview", "Settings", "Users", "Roles", "Logs"]
    assert launcher.client_button.text() == "Open client"
    visible_text = " ".join(button.text() for button in launcher.findChildren(QtWidgets.QPushButton))
    assert "Refresh" not in visible_text
    launcher.client()
    assert launcher.status.text() == "SubSpace client opened."


def test_launcher_settings_edit_all_non_database_server_properties(qtbot, runtime, monkeypatch):
    from installer import launch
    from installer.wizard import ServerLauncher

    monkeypatch.setattr(launch, "server_status", lambda directory: ("stopped", None, False))
    launcher = ServerLauncher(runtime.directory)
    qtbot.addWidget(launcher)
    assert set(launcher.property_fields) == set(PROPERTY_DEFAULTS)
    assert launcher.property_fields["email.smtp.password"].echoMode() == QtWidgets.QLineEdit.EchoMode.Password
    assert launcher.property_fields["spring.application.name"].isReadOnly()
    assert not launcher.property_fields["spring.main.allow-bean-definition-overriding"].isEnabled()
    launcher.property_fields["spring.main.allow-bean-definition-overriding"].setCurrentIndex(1)
    launcher.property_fields["subspace.system.name"].setText("Test System")
    launcher.property_fields["plugins.directory"].setText(str(runtime.directory / "custom-plugins"))
    launcher.save_settings()
    saved = runtime.read_properties()
    assert saved["spring.application.name"] == PROPERTY_DEFAULTS["spring.application.name"]
    assert saved["spring.main.allow-bean-definition-overriding"] == "true"
    assert saved["subspace.system.name"] == "Test System"
    assert saved["plugins.directory"] == str(runtime.directory / "custom-plugins")
    assert not any(key.startswith(("spring.datasource.", "spring.jpa.")) for key in saved)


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
