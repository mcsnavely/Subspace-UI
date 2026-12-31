# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import io

import SubSpace_Gui_Main as entry
from utils.legal_notice import startup_notice_lines
from utils.version import UI_VERSION


def test_startup_notice_is_written_line_by_line_to_the_log_stream():
    stream = io.StringIO()
    entry.write_startup_notice(stream)
    assert stream.getvalue().splitlines() == startup_notice_lines("SubSpace", UI_VERSION)
