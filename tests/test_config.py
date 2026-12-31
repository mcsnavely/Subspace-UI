# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import pytest

from config import AppConfig, load_config


@pytest.mark.parametrize("appearance,expected_scheme", [
    ("", "system"),
    ("\n[appearance]\ncolor_scheme = brown\n", "brown"),
    ("\n[appearance]\ncolor_scheme = colorful\n", "colorful"),
])
def test_load_config_reads_connection_and_status_properties(tmp_path, appearance, expected_scheme):
    config_path = tmp_path / "application.properties"
    config_path.write_text(
        "[connection]\n"
        "host = subspace.example\n"
        "port = 701\n"
        "use_encryption = false\n"
        "user_id = 42\n"
        "user_name = Test User\n"
        "password = secret\n"
        "\n"
        "[system_status]\n"
        "refresh_interval_seconds = 30\n" + appearance,
        encoding="utf-8")

    config = load_config(config_path)

    assert config.host == "subspace.example"
    assert config.port == 701
    assert config.use_encryption is False
    assert config.user_id == "42"
    assert config.user_name == "Test User"
    assert config.password == "secret"
    assert config.system_status_refresh_interval_seconds == 30
    assert config.color_scheme == expected_scheme
    assert config.message_poll_interval_seconds == 300
    assert config.chat_room_retention_days == 30
    assert config.max_log_size_bytes == 5 * 1024 * 1024


def test_app_config_repr_masks_password():
    config = AppConfig("localhost", 1776, True, "1", "Test User", "sensitive-password", 15)

    assert "sensitive-password" not in repr(config)


@pytest.mark.parametrize("interval", [1, 300, 600])
def test_message_poll_interval_is_configurable(tmp_path, interval):
    path = tmp_path / "application.properties"
    path.write_text(
        "[connection]\nhost=localhost\nport=700\nuse_encryption=true\n"
        "user_id=1\nuser_name=Test\npassword=test\n"
        "[system_status]\nrefresh_interval_seconds=15\n"
        "[messaging]\npoll_interval_seconds={}\n".format(interval))
    assert load_config(path).message_poll_interval_seconds == interval


@pytest.mark.parametrize("interval", [0, -1, 2147484, "invalid"])
def test_invalid_message_poll_interval_fails_explicitly(tmp_path, interval):
    path = tmp_path / "application.properties"
    path.write_text(
        "[connection]\nhost=localhost\nport=700\nuse_encryption=true\n"
        "user_id=1\nuser_name=Test\npassword=test\n"
        "[system_status]\nrefresh_interval_seconds=15\n"
        "[messaging]\npoll_interval_seconds={}\n".format(interval))
    with pytest.raises(ValueError):
        load_config(path)


@pytest.mark.parametrize("days", [1, 15, 30, 36500])
def test_chat_retention_property(tmp_path, days):
    path = tmp_path / "application.properties"
    path.write_text(
        "[connection]\nhost=localhost\nport=700\nuse_encryption=true\n"
        "user_id=1\nuser_name=Test\npassword=test\n"
        "[system_status]\nrefresh_interval_seconds=15\n"
        "[maintenance]\nchat_room_retention_days={}\n".format(days))
    assert load_config(path).chat_room_retention_days == days


@pytest.mark.parametrize("days", [0, -1, 36501, "invalid", "1.5"])
def test_invalid_chat_retention_property(tmp_path, days):
    path = tmp_path / "application.properties"
    path.write_text(
        "[connection]\nhost=localhost\nport=700\nuse_encryption=true\n"
        "user_id=1\nuser_name=Test\npassword=test\n"
        "[system_status]\nrefresh_interval_seconds=15\n"
        "[maintenance]\nchat_room_retention_days={}\n".format(days))
    with pytest.raises(ValueError):
        load_config(path)


def test_log_size_is_configurable_and_must_be_positive(tmp_path):
    path = tmp_path / "application.properties"
    path.write_text(
        "[connection]\nhost=localhost\nport=700\nuse_encryption=true\n"
        "user_id=1\nuser_name=Test\npassword=test\n"
        "[system_status]\nrefresh_interval_seconds=15\n"
        "[logging]\nmax_size_bytes=2048\n")
    assert load_config(path).max_log_size_bytes == 2048

    path.write_text(
        "[connection]\nhost=localhost\nport=700\nuse_encryption=true\n"
        "user_id=1\nuser_name=Test\npassword=test\n"
        "[system_status]\nrefresh_interval_seconds=15\n"
        "[logging]\nmax_size_bytes=0\n")
    with pytest.raises(ValueError, match="logging.max_size_bytes"):
        load_config(path)