# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import logging
import sqlite3
from contextlib import closing

from installer import core
from installer.previous_installation import PreviousInstallation, load_previous_installation, update_client_properties


def test_loads_server_settings_administrator_and_password(payload, options):
    core.install(payload, options, lambda *args: None)

    previous = load_previous_installation(options.directory)

    assert (previous.user_id, previous.first_name, previous.last_name, previous.password) == \
        ("1000", "Test", "Admin", "test%secret")
    assert previous.server_properties == options.resolved_server_properties()


def test_server_settings_skip_comments_blank_and_unknown_lines(tmp_path):
    (tmp_path / "server.properties").write_text(
        "# useEncryption=false\n\nunknown=1\nnot a setting\nuseEncryption = false\nserver.port=1999\n")
    assert load_previous_installation(tmp_path).server_properties == {"useEncryption": "false", "server.port": "1999"}


def test_missing_or_unreadable_settings_are_logged_and_left_out(tmp_path, caplog):
    (tmp_path / "application.properties").write_text("not = in a section\n")
    (tmp_path / "server.properties").write_bytes(b"\xff\xfe")
    with caplog.at_level(logging.WARNING):
        assert load_previous_installation(tmp_path) == PreviousInstallation()
    assert "existing server settings" in caplog.text
    assert "existing client settings" in caplog.text
    assert load_previous_installation(tmp_path / "missing") == PreviousInstallation()


def test_client_without_connection_section_loads_no_administrator(tmp_path):
    (tmp_path / "application.properties").write_text("[appearance]\ncolor_scheme = brown\n")
    assert load_previous_installation(tmp_path) == PreviousInstallation()


def client_properties(directory, user_id, user_name):
    (directory / "application.properties").write_text(
        f"[connection]\nuser_id = {user_id}\nuser_name = {user_name}\npassword = secret\n")


def test_administrator_name_falls_back_to_the_client_user_name(tmp_path, caplog):
    client_properties(tmp_path, 7, "Grace Brewster Hopper")
    assert load_previous_installation(tmp_path).first_name == "Grace Brewster"
    assert load_previous_installation(tmp_path).last_name == "Hopper"

    client_properties(tmp_path, 7, "Cher")
    assert (load_previous_installation(tmp_path).first_name, load_previous_installation(tmp_path).last_name) == \
        ("Cher", "")

    with closing(sqlite3.connect(tmp_path / "subspace_db.sqlite")) as database, database:
        database.execute("CREATE TABLE Property (id INTEGER PRIMARY KEY, value TEXT)")
        database.execute("INSERT INTO Property VALUES (7, 'not base64!')")
        database.execute("INSERT INTO Property VALUES (8, 'e30=')")
    with caplog.at_level(logging.WARNING):
        assert load_previous_installation(tmp_path).first_name == "Cher"
    assert "Could not read administrator 7" in caplog.text

    for user_id in (8, 9):
        client_properties(tmp_path, user_id, "Ada Lovelace")
        assert load_previous_installation(tmp_path).first_name == "Ada"


def test_client_properties_update_keeps_comments_and_unmanaged_settings():
    text = ("# my settings\n[connection]\nhost = example.org\ntimeout: 5\nstray line\n# user_id = 16\nUser_ID = 8\n\n"
            "[appearance]\ncolor_scheme = cyberpunk\n\n[files]\n; downloads\n\n[logging]\nmax_size_bytes = 1")

    updated = update_client_properties(
        text,
        {"connection": {"host": "127.0.0.1", "user_id": "1000", "password": "new"}, "server": {"jar_path": "s.jar"}},
        {"appearance": {"color_scheme": "system"}, "files": {"download_path": "/d"},
         "messaging": {"poll_interval_seconds": "300"}})

    assert updated == (
        "# my settings\n[connection]\nhost = 127.0.0.1\ntimeout: 5\nstray line\n# user_id = 16\nuser_id = 1000\npassword = new\n\n"
        "[appearance]\ncolor_scheme = cyberpunk\n\n[files]\ndownload_path = /d\n; downloads\n\n"
        "[logging]\nmax_size_bytes = 1\n\n[messaging]\npoll_interval_seconds = 300\n\n[server]\njar_path = s.jar\n")
    assert update_client_properties("", {"server": {"jar_path": "s.jar"}}, {}) == "[server]\njar_path = s.jar\n"
