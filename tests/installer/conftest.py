# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import hashlib
import json
import os
from pathlib import Path
import sys
import zipfile

import pytest

from installer.core import MANAGER_APP, MANAGER_EXECUTABLE, InstallOptions, PAYLOAD_FILES


@pytest.fixture(autouse=True)
def menu_bar_handoff(monkeypatch):
    """Record the wizard's hand-off to the menu-bar app instead of touching launchd or opening apps."""
    from installer import wizard

    calls = []
    monkeypatch.setattr(wizard, "register_installation",
                        lambda directory, start_at_login: calls.append(("register", directory, start_at_login)))
    monkeypatch.setattr(wizard, "open_manager", lambda directory: calls.append(("open", directory)))
    return calls


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    """Keep the wizard's default ~/SubSpace folder from reading a real installation on this machine."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    return home


@pytest.fixture
def options(tmp_path):
    return InstallOptions(
        tmp_path / "Installed SubSpace", 1000, "Test", "Admin", "test%secret",
        server_properties={
            "email.smtp.host": "smtp.example.invalid",
            "email.smtp.port": "587",
            "email.smtp.username": "installer-test@example.invalid",
            "email.smtp.password": "installer-test-password",
        })


@pytest.fixture
def payload(tmp_path, monkeypatch):
    from installer import core

    directory = tmp_path / "payload"
    directory.mkdir()
    create = """
    CREATE TABLE PropertyGroup (id INTEGER PRIMARY KEY, name TEXT);
    CREATE TABLE Property (id INTEGER PRIMARY KEY AUTOINCREMENT, groupId INTEGER, name TEXT, value TEXT);
    CREATE TABLE Member (id INTEGER PRIMARY KEY, userId INTEGER);
    CREATE TABLE RemoteLogin (id INTEGER PRIMARY KEY, userId TEXT);
    """
    role = base64.b64encode(json.dumps({"superAdmin": True, "enabled": True}).encode()).decode()
    load = f"""
    INSERT INTO PropertyGroup VALUES (4, 'users'), (5, 'roles');
    INSERT INTO Property VALUES (9, 5, 'SuperAdminRole', '{role}');
    INSERT INTO Property VALUES (8, 4, 'Seed.User', 'e30=');
    """
    with zipfile.ZipFile(directory / "server.jar", "w") as archive:
        archive.writestr("BOOT-INF/classes/script/init_db_create.sql", create)
        archive.writestr("BOOT-INF/classes/script/init_db_load.sql", load)
    with zipfile.ZipFile(directory / "client.zip", "w") as archive:
        archive.writestr("SubSpace-client", b"mock executable")
    with zipfile.ZipFile(directory / "theme-builder.zip", "w") as archive:
        archive.writestr("SubSpace-theme-builder", b"mock theme builder")
    with zipfile.ZipFile(directory / "server-manager.zip", "w") as archive:
        if sys.platform == "darwin":
            archive.writestr(f"{MANAGER_APP}/Contents/MacOS/SubSpace Server", b"mock menu-bar app")
            archive.writestr(f"{MANAGER_APP}/Contents/Info.plist", b"<plist/>")
        else:
            archive.writestr(MANAGER_EXECUTABLE, b"mock server manager")
    with zipfile.ZipFile(directory / "ui.zip", "w") as archive:
        archive.writestr("SubSpace_Gui_Main.py", "print('client source')")
        archive.writestr("utils/example.py", "example = True")
    refresh_manifest(directory)
    monkeypatch.setattr(core, "validate_java", lambda: Path("/usr/bin/java"))
    return directory


def refresh_manifest(directory):
    checksums = {}
    for name in PAYLOAD_FILES:
        checksums[name] = hashlib.sha256((directory / name).read_bytes()).hexdigest()
    (directory / "manifest.json").write_text(json.dumps({
        "platform": sys.platform, "architecture": os.uname().machine, "sha256": checksums}))
