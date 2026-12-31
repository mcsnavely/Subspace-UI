# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import pytest

from utils.utilities import is_base64_encoded


@pytest.mark.parametrize(("value", "expected"), [
    ("", False), (None, False), ("AAAA", True), ("AA==", True), ("AAA=", True),
    ("AAAAAA==", True), ("A===", False), ("AAAA=", False), ("AA=A", False),
    ("AA\n=", False), ("éAAA", False), ("AAAA" * 250_000, True),
])
def test_base64_detection(value, expected):
    assert is_base64_encoded(value) is expected
