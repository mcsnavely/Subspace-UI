# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import re
from pathlib import PurePosixPath


def validate_file_configuration(configuration):
    if not isinstance(configuration, dict):
        raise ValueError("Invalid file configuration.")
    if any(not isinstance(configuration.get(field), str) for field in ("root", "excludeRegex")):
        raise ValueError("Root and exclude regex must be text.")
    entries = configuration.get("entries")
    if not isinstance(entries, list):
        raise ValueError("File entries must be a list.")
    paths = set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("Invalid file entry.")
        path = entry.get("path")
        if not isinstance(path, str) or not path:
            raise ValueError("Paths must be nonempty, root-relative paths using '/'.")
        if (PurePosixPath(path).is_absolute() or ".." in re.split(r"[/\\]", path)
                or path.startswith("\\") or re.match(r"(?i)^[a-z]:", path) or "\0" in path):
            raise ValueError("Paths must stay within the configured root.")
        normalized = str(PurePosixPath(path))
        if normalized != path:
            raise ValueError("Paths must be normalized using '/' separators.")
        if normalized in paths:
            raise ValueError("Duplicate path: " + path)
        paths.add(normalized)
        if entry.get("type") not in ("file", "directory"):
            raise ValueError("Entry type must be file or directory.")
        size = entry.get("size")
        if entry["type"] == "file" and (type(size) is not int or not 0 <= size <= 9223372036854775807):
            raise ValueError("File sizes must be nonnegative 64-bit integers in bytes.")
        if entry["type"] == "directory" and size is not None:
            raise ValueError("Directories do not have a file size.")
        if path == "." and entry["type"] != "directory":
            raise ValueError("The root entry must be a directory.")
        if not isinstance(entry.get("description"), str):
            raise ValueError("Descriptions must be text.")
    return configuration

