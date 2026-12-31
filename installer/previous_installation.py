# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

"""Settings of an existing SubSpace installation, used as installer defaults and kept on upgrade."""

import base64
from configparser import ConfigParser, Error as ConfigParserError
from contextlib import closing
from dataclasses import dataclass, field
import json
import logging
from pathlib import Path
import re
import sqlite3

from installer.server_properties import PROPERTY_DEFAULTS


logger = logging.getLogger(__name__)

CLIENT_PROPERTIES = "application.properties"
SERVER_PROPERTIES = "server.properties"
DATABASE_NAME = "subspace_db.sqlite"


@dataclass(frozen=True)
class PreviousInstallation:
    user_id: str = ""
    first_name: str = ""
    last_name: str = ""
    password: str = field(default="", repr=False)
    server_properties: dict = field(default_factory=dict, repr=False)


def load_previous_installation(directory):
    """Read the settings of the SubSpace installation in directory.

    Each settings file is optional; anything unreadable is logged and left out so the installer's own
    defaults fill the gap.
    """
    directory = Path(directory)
    logger.info("Loading settings from the existing installation in %s.", directory)
    server_properties = _read_server_properties(directory / SERVER_PROPERTIES)
    connection = _read_connection(directory / CLIENT_PROPERTIES)
    user_id = connection.get("user_id", "")
    first_name, last_name = _administrator_name(directory / DATABASE_NAME, user_id, connection.get("user_name", ""))
    previous = PreviousInstallation(user_id, first_name, last_name, connection.get("password", ""),
                                    server_properties)
    logger.info("Loaded %d server settings and administrator %s from the existing installation.",
                len(server_properties), user_id or "(none)")
    return previous


def _read_server_properties(path):
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        logger.warning("Could not read the existing server settings in %s.", path, exc_info=True)
        return {}
    properties = {}
    for line in lines:
        key, separator, value = line.partition("=")
        key = key.strip()
        if separator and key in PROPERTY_DEFAULTS and not key.startswith(("#", "!")):
            properties[key] = value.strip()
    return properties


def _read_connection(path):
    parser = ConfigParser(interpolation=None)
    try:
        with path.open(encoding="utf-8") as properties:
            parser.read_file(properties)
    except (OSError, UnicodeError, ConfigParserError):
        logger.warning("Could not read the existing client settings in %s.", path, exc_info=True)
        return {}
    return {key: value.strip() for key, value in parser.items("connection")} if parser.has_section("connection") \
        else {}


def _administrator_name(database, user_id, user_name):
    """The administrator's first and last names from the database, or split from the client's user name."""
    if user_id.isdigit() and database.is_file():
        try:
            with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as connection:
                row = connection.execute("SELECT value FROM Property WHERE id = ?", (int(user_id),)).fetchone()
            if row is not None:
                user = json.loads(base64.b64decode(row[0], validate=True))
                if isinstance(user.get("firstName"), str) and isinstance(user.get("lastName"), str):
                    return user["firstName"], user["lastName"]
        except (sqlite3.Error, ValueError, TypeError, AttributeError):
            logger.warning("Could not read administrator %s from %s.", user_id, database, exc_info=True)
    first_name, _, last_name = user_name.strip().rpartition(" ")
    return (first_name, last_name) if first_name else (last_name, "")


def update_client_properties(text, managed, defaults):
    """Update client properties text in place, keeping comments and every setting the installer doesn't manage.

    managed values replace existing ones; defaults are added only where a setting is missing. Both map section
    names to {key: value}.
    """
    lines = text.splitlines(keepends=True)
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"
    sections = {section: dict(values) for section, values in defaults.items()}
    for section, values in managed.items():
        sections.setdefault(section, {}).update(values)
    for section, values in sections.items():
        _update_section(lines, section, values, set(managed.get(section, ())))
    return "".join(lines)


def _update_section(lines, section, values, replaced_keys):
    start, end = _section_bounds(lines, section)
    if start is None:
        if lines and lines[-1].strip():
            lines.append("\n")
        lines.append(f"[{section}]\n")
        lines.extend(f"{key} = {value}\n" for key, value in values.items())
        return
    present = set()
    insert_at = start + 1
    for index in range(start + 1, end):
        stripped = lines[index].strip()
        if not stripped or stripped.startswith(("#", ";")):
            continue
        insert_at = index + 1
        match = re.match(r"\s*([^=:\s][^=:]*?)\s*[=:]", lines[index])
        key = match.group(1).lower() if match else None
        if key in values:
            present.add(key)
            if key in replaced_keys:
                lines[index] = f"{key} = {values[key]}\n"
    lines[insert_at:insert_at] = [f"{key} = {value}\n" for key, value in values.items() if key not in present]


def _section_bounds(lines, section):
    start = None
    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            if start is not None:
                return start, index
            if stripped[1:-1].strip() == section:
                start = index
    return start, len(lines)
