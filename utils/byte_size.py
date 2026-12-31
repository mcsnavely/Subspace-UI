# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

_UNITS = ("KB", "MB", "GB", "TB", "PB")


def format_byte_size(size):
    """Format a byte count using the largest binary unit that keeps the value at least 1."""
    if size is None or isinstance(size, bool) or not isinstance(size, (int, float)) or size < 0:
        return None
    if size < 1024:
        return f"{int(size)} B"
    value = float(size)
    unit = "B"
    for unit in _UNITS:
        value /= 1024
        if value < 1024 or unit == _UNITS[-1]:
            break
    return f"{value:.1f} {unit}"
