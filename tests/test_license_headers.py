# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import re
import shutil
import subprocess
from pathlib import Path

import pytest

from utils.legal_notice import ADDITIONAL_TERMS, ATTRIBUTION, COPYRIGHT

REPO_ROOT = Path(__file__).resolve().parents[1]
SOURCE_SUFFIXES = {".py": "#", ".sh": "#", ".feature": "#", ".java": "//", ".gradle": "//", ".sql": "--"}


def expected_header(prefix):
    lines = (COPYRIGHT,
             ATTRIBUTION,
             "SPDX-License-Identifier: GPL-3.0-only",
             "Part of SubSpace. Licensed under the GNU General Public License version 3 with additional",
             "terms under section 7. See the LICENSE and NOTICE files in the project root.")
    return "".join(f"{prefix} {line}\n" for line in lines)


def comment_prefix(path):
    return "#" if path.name.endswith("Dockerfile") else SOURCE_SUFFIXES.get(path.suffix)


def collapse(text):
    return re.sub(r"\s+", " ", text)


@pytest.mark.skipif(shutil.which("git") is None, reason="git lists the project's source files")
def test_every_source_file_starts_with_the_copyright_header():
    names = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=REPO_ROOT,
                           check=True, capture_output=True, text=True).stdout.splitlines()
    checked, missing = 0, []
    for name in names:
        path = REPO_ROOT / name
        prefix = comment_prefix(path)
        if prefix is None or not path.is_file():
            continue
        checked += 1
        text = path.read_text(encoding="utf-8")
        if text.startswith("#!"):
            text = text.partition("\n")[2]
        if not text.startswith(expected_header(prefix)):
            missing.append(name)
    assert checked > 0
    assert missing == [], "Add this header (with the file's comment syntax):\n" + expected_header("#")


def test_notice_matches_the_about_dialog_terms_and_license_is_gpl_v3():
    notice = collapse((REPO_ROOT / "NOTICE").read_text(encoding="utf-8"))
    assert COPYRIGHT in notice and ATTRIBUTION in notice
    for term in ADDITIONAL_TERMS:
        assert collapse(term) in notice
    assert "GNU GENERAL PUBLIC LICENSE\n                       Version 3, 29 June 2007" in (
        REPO_ROOT / "LICENSE").read_text(encoding="utf-8")
