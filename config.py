# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from configparser import ConfigParser
from dataclasses import dataclass, field
from pathlib import Path
import sys

from utils.bounded_log import DEFAULT_LOG_SIZE_BYTES


DEFAULT_CONFIG_PATH = (Path(sys.executable) if getattr(sys, "frozen", False)
                       else Path(__file__)).with_name("application.properties")
# Not a theme file: the operating system's native style, colors and light/dark appearance.
SYSTEM_COLOR_SCHEME = "system"


@dataclass(frozen=True)
class AppConfig:
    host: str
    port: int
    use_encryption: bool
    user_id: str
    user_name: str
    password: str = field(repr=False)
    system_status_refresh_interval_seconds: int
    color_scheme: str = SYSTEM_COLOR_SCHEME
    message_poll_interval_seconds: int = 300
    download_path: str = ""
    plugin_path: str = "~/.subspace/client-plugins"
    chat_room_retention_days: int = 30
    server_jar_path: str = ""
    max_log_size_bytes: int = DEFAULT_LOG_SIZE_BYTES

    def __post_init__(self):
        if type(self.message_poll_interval_seconds) is not int or not 1 <= self.message_poll_interval_seconds <= 2147483:
            raise ValueError("messaging.poll_interval_seconds must be between 1 and 2147483")
        if type(self.chat_room_retention_days) is not int or not 1 <= self.chat_room_retention_days <= 36500:
            raise ValueError("maintenance.chat_room_retention_days must be between 1 and 36500")
        if type(self.max_log_size_bytes) is not int or not 1 <= self.max_log_size_bytes <= 2147483647:
            raise ValueError("logging.max_size_bytes must be between 1 and 2147483647")


def load_config(path=DEFAULT_CONFIG_PATH):
    parser = ConfigParser(interpolation=None)
    if not parser.read(path):
        raise FileNotFoundError("Application properties file not found: {0}".format(path))

    refresh_interval = parser.getint("system_status", "refresh_interval_seconds")
    if refresh_interval <= 0:
        raise ValueError("system_status.refresh_interval_seconds must be greater than zero")

    return AppConfig(
        host=parser.get("connection", "host"),
        port=parser.getint("connection", "port"),
        use_encryption=parser.getboolean("connection", "use_encryption"),
        user_id=parser.get("connection", "user_id"),
        user_name=parser.get("connection", "user_name"),
        password=parser.get("connection", "password"),
        system_status_refresh_interval_seconds=refresh_interval,
        color_scheme=parser.get("appearance", "color_scheme", fallback=SYSTEM_COLOR_SCHEME).strip(),
        message_poll_interval_seconds=parser.getint("messaging", "poll_interval_seconds", fallback=300),
        download_path=parser.get("files", "download_path", fallback=""),
        plugin_path=parser.get("plugins", "path", fallback="~/.subspace/client-plugins"),
        chat_room_retention_days=parser.getint("maintenance", "chat_room_retention_days", fallback=30),
        server_jar_path=parser.get("server", "jar_path", fallback=""),
        max_log_size_bytes=parser.getint("logging", "max_size_bytes", fallback=DEFAULT_LOG_SIZE_BYTES),
    )