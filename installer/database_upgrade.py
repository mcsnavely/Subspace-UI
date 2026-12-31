# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

"""Conservative, non-destructive SQLite schema upgrades."""

import base64
import json
import re
import sqlite3
import zipfile
from contextlib import closing

from controller.data_transfer_objects.user_model import UserBuilder


class DatabaseUpgradeError(ValueError):
    pass


def _quote(name):
    return '"' + name.replace('"', '""') + '"'


def _normalize(sql):
    tokens = re.findall(r"'(?:''|[^'])*'|\"(?:\"\"|[^\"])*\"|`(?:``|[^`])*`|\[[^\]]*\]|\w+|[^\s]", sql)
    return tuple(token if token.startswith(("'", '"', "`", "[")) else token.lower() for token in tokens)


def _definitions(sql):
    if "--" in sql or "/*" in sql:
        raise DatabaseUpgradeError("Table definitions with SQL comments cannot be safely compared.")
    start = sql.find("(")
    if start < 0:
        raise DatabaseUpgradeError("Unsupported table definition.")
    parts = []
    depth = 1
    quote = None
    part = start + 1
    index = part
    while index < len(sql):
        char = sql[index]
        if quote:
            if char == quote:
                if index + 1 < len(sql) and sql[index + 1] == quote and quote != "]":
                    index += 1
                else:
                    quote = None
        elif char in "'\"`[":
            quote = "]" if char == "[" else char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                parts.append(sql[part:index].strip())
                return parts, _normalize(sql[index + 1:])
        elif char == "," and depth == 1:
            parts.append(sql[part:index].strip())
            part = index + 1
        index += 1
    raise DatabaseUpgradeError("Unsupported table definition.")


def _objects(connection, kind):
    return dict(connection.execute(
        "SELECT name, sql FROM sqlite_master WHERE type = ? AND sql IS NOT NULL "
        "AND name NOT LIKE 'sqlite_%'", (kind,)))


def _columns(connection, name):
    rows = connection.execute(f"PRAGMA table_xinfo({_quote(name)})").fetchall()
    if any(row[6] for row in rows):
        raise DatabaseUpgradeError(f"Table {name} has unsupported generated or hidden columns.")
    return {row[1]: row[2:6] for row in rows}


def _column_name(definition):
    match = re.match(r'\s*(?:"((?:""|[^"])*)"|`((?:``|[^`])*)`|\[([^\]]*)\]|([A-Za-z_][\w$]*))',
                     definition)
    if match is None:
        return None
    return next(value for value in match.groups() if value is not None).replace('""', '"').replace('``', '`')


def _upgrade_schema(database, reference):
    old_tables = _objects(database, "table")
    target_tables = _objects(reference, "table")
    for name, target_sql in target_tables.items():
        if name not in old_tables:
            database.execute(target_sql)
            continue
        old_columns = _columns(database, name)
        target_columns = _columns(reference, name)
        if set(old_columns) - set(target_columns):
            raise DatabaseUpgradeError(f"Table {name} contains columns absent from the new layout.")
        if any(old_columns[column] != target_columns[column] for column in old_columns):
            raise DatabaseUpgradeError(f"Table {name} has incompatible column definitions.")
        old_parts, old_suffix = _definitions(old_tables[name])
        target_parts, target_suffix = _definitions(target_sql)
        old_definitions = {_normalize(part) for part in old_parts}
        target_definitions = {_normalize(part) for part in target_parts}
        if old_suffix != target_suffix or not old_definitions.issubset(target_definitions):
            raise DatabaseUpgradeError(f"Table {name} has incompatible constraints.")
        added = set(target_columns) - set(old_columns)
        for definition in target_parts:
            if _normalize(definition) in old_definitions:
                continue
            column = _column_name(definition)
            if column not in added:
                raise DatabaseUpgradeError(f"Table {name} has unsupported new constraints.")
            database.execute(f"ALTER TABLE {_quote(name)} ADD COLUMN {definition}")
    old_indexes = _objects(database, "index")
    for name, sql in _objects(reference, "index").items():
        if name in old_indexes:
            if _normalize(old_indexes[name]) != _normalize(sql):
                raise DatabaseUpgradeError(f"Index {name} has an incompatible definition.")
        else:
            database.execute(sql)


def _merge_catalog(database, reference):
    tables = _objects(reference, "table")
    for name, keys in (("RoleFieldMapping", ("component", "action")),
                       ("AvailableServices", ("componentName", "targetAction"))):
        if name not in tables:
            continue
        columns = [row[1] for row in reference.execute(f"PRAGMA table_info({_quote(name)})") if not row[5]]
        if not set(keys).issubset(columns):
            raise DatabaseUpgradeError(f"The new {name} catalog has an unsupported layout.")
        fields = ", ".join(_quote(column) for column in columns)
        where = " AND ".join(f"{_quote(key)} IS ?" for key in keys)
        insert = f"INSERT INTO {_quote(name)} ({fields}) VALUES ({', '.join('?' for _ in columns)})"
        for row in reference.execute(f"SELECT {fields} FROM {_quote(name)}"):
            values = dict(zip(columns, row))
            if database.execute(f"SELECT 1 FROM {_quote(name)} WHERE {where}",
                                tuple(values[key] for key in keys)).fetchone() is None:
                database.execute(insert, row)


def _update_administrator(database, options):
    groups = dict(database.execute("SELECT name, id FROM PropertyGroup"))
    if not {"users", "roles"}.issubset(groups):
        raise DatabaseUpgradeError("The old database does not contain its user and role groups.")
    roles = database.execute("SELECT id, value FROM Property WHERE groupId = ? ORDER BY id",
                             (groups["roles"],)).fetchall()
    super_roles = set()
    for role_id, value in roles:
        role = json.loads(base64.b64decode(value, validate=True))
        if role.get("superAdmin") is True and role.get("enabled") is True:
            super_roles.add(str(role_id))
    if not super_roles:
        raise DatabaseUpgradeError("The old database has no enabled super-administrator role.")
    existing = database.execute("SELECT groupId, value FROM Property WHERE id = ?", (options.user_id,)).fetchone()
    if existing is None:
        user = (UserBuilder().with_id(str(options.user_id)).with_first_name(options.first_name.strip())
                .with_last_name(options.last_name.strip())
                .with_password(UserBuilder.hash_password(options.password))
                .with_role_ids([min(super_roles, key=int)]).build())
        data = vars(user).copy()
        data.pop("id")
    else:
        if existing[0] != groups["users"]:
            raise DatabaseUpgradeError("The chosen administrator ID belongs to another database property.")
        data = json.loads(base64.b64decode(existing[1], validate=True))
        if not super_roles.intersection(map(str, data.get("assignedRoleIds", []))):
            raise DatabaseUpgradeError("The chosen existing user is not a super administrator.")
        if data.get("banned") or data.get("blackListed"):
            raise DatabaseUpgradeError("The chosen administrator is banned or blacklisted.")
        data.update(firstName=options.first_name.strip(), lastName=options.last_name.strip(),
                    passwordHash=UserBuilder.hash_password(options.password))
    name = f"{data['firstName']}.{data['lastName']}"
    value = base64.b64encode(json.dumps(data).encode("utf-8")).decode("ascii")
    if database.execute(
            "SELECT 1 FROM Property WHERE groupId = ? AND id != ? AND lower(trim(name)) = lower(trim(?))",
            (groups["users"], options.user_id, name)).fetchone():
        raise DatabaseUpgradeError("The chosen administrator name belongs to another user.")
    if existing is None:
        database.execute("INSERT INTO Property (id, groupId, name, value) VALUES (?, ?, ?, ?)",
                         (options.user_id, groups["users"], name, value))
    else:
        database.execute("UPDATE Property SET name = ?, value = ? WHERE id = ?",
                         (name, value, options.user_id))
    actual = database.execute("SELECT groupId, name, value FROM Property WHERE id = ?",
                              (options.user_id,)).fetchone()
    if actual != (groups["users"], name, value):
        raise DatabaseUpgradeError("The administrator account could not be updated safely.")


def _check_preserved_data(database, options):
    tables = database.execute(
        "SELECT name, sql FROM original.sqlite_master WHERE type = 'table' "
        "AND name NOT LIKE 'sqlite_%'").fetchall()
    for name, sql in tables:
        rows = database.execute(f"PRAGMA original.table_xinfo({_quote(name)})").fetchall()
        if not rows or any(row[6] for row in rows):
            raise DatabaseUpgradeError(f"Cannot verify preservation of table {name}.")
        columns = [f"{_quote(row[1])} COLLATE BINARY" for row in rows]
        _, suffix = _definitions(sql)
        if not {"without", "rowid"}.issubset(suffix):
            names = {row[1].lower() for row in rows}
            rowid = next((name for name in ("_rowid_", "rowid", "oid") if name not in names), None)
            if rowid is None:
                raise DatabaseUpgradeError(f"Cannot verify row identifiers in table {name}.")
            columns.append(_quote(rowid))
        columns = ", ".join(columns)
        where = " WHERE id != ?" if name == "Property" else ""
        parameters = (options.user_id, options.user_id) if where else ()
        difference = database.execute(
            f"SELECT 1 FROM (SELECT {columns}, COUNT(*) FROM original.{_quote(name)}{where} "
            f"GROUP BY {columns} EXCEPT SELECT {columns}, COUNT(*) FROM main.{_quote(name)}{where} "
            f"GROUP BY {columns}) LIMIT 1", parameters).fetchone()
        if difference is not None:
            raise DatabaseUpgradeError(f"Existing data in table {name} would be lost or changed.")


def upgrade_database(jar, path, original, options):
    with zipfile.ZipFile(jar) as archive:
        create = archive.read("BOOT-INF/classes/script/init_db_create.sql").decode("utf-8")
        load = archive.read("BOOT-INF/classes/script/init_db_load.sql").decode("utf-8")
    with closing(sqlite3.connect(":memory:")) as reference, closing(sqlite3.connect(path, uri=True)) as database:
        reference.executescript(create + "\n" + load)
        if database.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise DatabaseUpgradeError("The old database failed its integrity check.")
        if database.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise DatabaseUpgradeError("The old database has invalid foreign keys.")
        database.execute("ATTACH DATABASE ? AS original", (original.as_uri() + "?mode=ro",))
        database.execute("BEGIN IMMEDIATE")
        try:
            _upgrade_schema(database, reference)
            expected_groups = {row[0] for row in reference.execute("SELECT name FROM PropertyGroup")}
            existing_groups = {row[0] for row in database.execute("SELECT name FROM PropertyGroup")}
            if not expected_groups.issubset(existing_groups):
                raise DatabaseUpgradeError("The old database is missing required property groups.")
            _merge_catalog(database, reference)
            _update_administrator(database, options)
            _check_preserved_data(database, options)
            if database.execute("PRAGMA foreign_key_check").fetchone() is not None:
                raise DatabaseUpgradeError("The upgraded database has invalid foreign keys.")
            if database.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise DatabaseUpgradeError("The upgraded database failed its integrity check.")
            database.commit()
        except (sqlite3.Error, ValueError, KeyError, TypeError):
            database.rollback()
            raise
