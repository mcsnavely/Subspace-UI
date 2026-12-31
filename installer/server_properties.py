# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from pathlib import Path

from utils.bounded_log import DEFAULT_LOG_SIZE_BYTES


PROPERTY_DEFAULTS = {
    "spring.application.name": "SubSpace-Server",
    "spring.main.allow-bean-definition-overriding": "true",
    "logging.level.root": "warn",
    "logging.max-size-bytes": str(DEFAULT_LOG_SIZE_BYTES),
    "tosser.maxAgeMillis": "20000",
    "tosser.cleanupIntervalMillis": "5000",
    "server.port": "1776",
    "subspace.system.name": "Electric Gypsy",
    "subspace.system.address": "127.0.0.1:${server.port}",
    "useEncryption": "true",
    "plugins.directory": "server-plugins",
    "plugins.data-directory": "server-plugin-data",
    "email.smtp.host": "",
    "email.smtp.port": "",
    "email.smtp.username": "",
    "email.smtp.password": "",
}

PROPERTY_LABELS = {
    "spring.application.name": "Application name",
    "spring.main.allow-bean-definition-overriding": "Allow bean definition overriding",
    "logging.level.root": "Root log level",
    "logging.max-size-bytes": "Maximum log size (bytes)",
    "tosser.maxAgeMillis": "Maximum message age (ms)",
    "tosser.cleanupIntervalMillis": "Cleanup interval (ms)",
    "server.port": "Server port",
    "subspace.system.name": "System name",
    "subspace.system.address": "System address",
    "useEncryption": "Encrypted connections",
    "plugins.directory": "Server plugins directory",
    "plugins.data-directory": "Server plugin data directory",
    "email.smtp.host": "Email SMTP host",
    "email.smtp.port": "Email SMTP port",
    "email.smtp.username": "Email SMTP username",
    "email.smtp.password": "Email SMTP password",
}

BOOLEAN_PROPERTIES = {
    "spring.main.allow-bean-definition-overriding",
    "useEncryption",
}
INTEGER_PROPERTIES = {
    "logging.max-size-bytes",
    "tosser.maxAgeMillis",
    "tosser.cleanupIntervalMillis",
    "server.port",
    "email.smtp.port",
}
PASSWORD_PROPERTIES = {"email.smtp.password"}
# The server replaces library beans with its own configuration and cannot start without overriding.
REQUIRED_PROPERTY_VALUES = {"spring.main.allow-bean-definition-overriding": "true"}
CHOICE_PROPERTIES = {
    "logging.level.root": ("trace", "debug", "info", "warn", "error", "off"),
}
_POSITIVE_INTEGER_MAXIMUMS = {
    "logging.max-size-bytes": 2147483647,
    "tosser.maxAgeMillis": 2147483647,
    "tosser.cleanupIntervalMillis": 2147483647,
}


def default_server_properties(directory=None, port=1776):
    properties = dict(PROPERTY_DEFAULTS)
    properties["server.port"] = str(port)
    if directory is not None:
        directory = Path(directory).expanduser().absolute()
        properties["plugins.directory"] = str(directory / "server-plugins")
        properties["plugins.data-directory"] = str(directory / "server-plugin-data")
    return properties


def validate_server_properties(values):
    unknown = set(values) - set(PROPERTY_DEFAULTS)
    if unknown:
        raise ValueError(f"Unsupported server property: {sorted(unknown)[0]}")
    missing = set(PROPERTY_DEFAULTS) - set(values)
    if missing:
        raise ValueError(f"Missing server property: {sorted(missing)[0]}")

    validated = {}
    for key in PROPERTY_DEFAULTS:
        value = str(values[key]).strip()
        if not value or any(character in value for character in "\r\n\0"):
            raise ValueError(f"{key} must have a non-empty value without line breaks.")
        if key in BOOLEAN_PROPERTIES:
            if value.lower() not in {"true", "false"}:
                raise ValueError(f"{key} must be true or false.")
            value = value.lower()
        elif key in CHOICE_PROPERTIES:
            if value.lower() not in CHOICE_PROPERTIES[key]:
                raise ValueError(f"Choose a valid value for {key}.")
            value = value.lower()
        elif key in INTEGER_PROPERTIES:
            if not value.isdigit() or int(value) < 1:
                raise ValueError(f"{key} must be a positive number.")
            if int(value) > _POSITIVE_INTEGER_MAXIMUMS.get(key, 65535):
                raise ValueError(f"{key} exceeds its maximum value.")
        validated[key] = REQUIRED_PROPERTY_VALUES.get(key, value)
    return validated


def spring_application_values(properties):
    values = dict(properties)
    for key in BOOLEAN_PROPERTIES:
        values[key] = properties[key] == "true"
    for key in INTEGER_PROPERTIES:
        values[key] = int(properties[key])
    return values
