# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import re
from typing import NamedTuple

# Bump with every UI release. The UI only connects to servers with the same major and minor numbers.
UI_VERSION = "0.43.0"

_VERSION_PATTERN = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:[-+][0-9A-Za-z.+-]*)?$")


class Version(NamedTuple):
    major: int
    minor: int
    patch: int

    def __str__(self):
        return "{0}.{1}.{2}".format(self.major, self.minor, self.patch)


def parse_version(text) -> Version:
    """Parses MAJOR.MINOR.PATCH, ignoring a trailing pre-release or build suffix such as -SNAPSHOT."""
    match = _VERSION_PATTERN.match(text.strip()) if isinstance(text, str) else None
    if match is None:
        raise ValueError("'{0}' is not a MAJOR.MINOR.PATCH version".format(text))
    return Version(*(int(part) for part in match.groups()))


def is_compatible(ui_version: Version, server_version: Version) -> bool:
    return (ui_version.major, ui_version.minor) == (server_version.major, server_version.minor)
