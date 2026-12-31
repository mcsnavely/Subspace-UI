# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

"""Copyright, license and attribution notices that every SubSpace application shows in its About screen."""

import logging
from html import escape

AUTHOR = "Michael C Snavely, Sr."
COPYRIGHT = f"Copyright (C) 2022-2026 {AUTHOR}"
ATTRIBUTION = f"Original author: {AUTHOR}"
LICENSE_URL = "https://www.gnu.org/licenses/gpl-3.0.html"
LICENSE_SUMMARY = ("This program comes with ABSOLUTELY NO WARRANTY. It is free software: you can redistribute it "
                   "and/or modify it under the terms of the GNU General Public License version 3 (GPL-3.0-only), "
                   "with these additional terms under section 7:")
ADDITIONAL_TERMS = (
    f"(b) All copies and modified versions must preserve the attribution \"{ATTRIBUTION}\" in source file "
    "headers and in the application's About dialog.",
    "(c) Modified versions must be clearly marked as modified and must not be represented as the original work.",
    "(e) This license does not grant rights to use the name \"SubSpace\" or associated logos.",
)
LICENSE_REFERENCE = f"See the LICENSE and NOTICE files or {LICENSE_URL}"
STARTUP_LICENSE = ("This program comes with ABSOLUTELY NO WARRANTY. It is licensed under the GNU General Public "
                   "License version 3 (GPL-3.0-only) with additional terms under section 7. " + LICENSE_REFERENCE)


def about_title(app_name: str) -> str:
    return f"About {app_name}"


def about_lines(app_name: str, version: str | None = None, description: str | None = None) -> list[str]:
    """Plain-text About screen for terminal tools; blank strings separate paragraphs."""
    lines = [f"{app_name} {version}" if version else app_name]
    if description:
        lines.append(description)
    lines += ["", COPYRIGHT, ATTRIBUTION, "", LICENSE_SUMMARY, *ADDITIONAL_TERMS, "", LICENSE_REFERENCE]
    return lines


def about_html(app_name: str, version: str | None = None, description: str | None = None) -> str:
    """Rich-text About screen for Qt dialogs, with a link to the full license."""
    title = escape(f"{app_name} {version}" if version else app_name)
    paragraphs = [f"<h3>{title}</h3>"]
    if description:
        paragraphs.append(f"<p>{escape(description)}</p>")
    paragraphs.append(f"<p>{escape(COPYRIGHT)}<br>{escape(ATTRIBUTION)}</p>")
    paragraphs.append(f"<p>{escape(LICENSE_SUMMARY)}</p>")
    paragraphs.append("<p>" + "<br>".join(escape(term) for term in ADDITIONAL_TERMS) + "</p>")
    paragraphs.append(f"<p>See the LICENSE and NOTICE files or "
                      f"<a href=\"{LICENSE_URL}\">{LICENSE_URL}</a>.</p>")
    return "".join(paragraphs)


def startup_notice_lines(app_name: str, version: str | None = None) -> list[str]:
    """The short copyright notice every application writes to its log when it starts."""
    return [f"{app_name} {version}" if version else app_name, COPYRIGHT, ATTRIBUTION, STARTUP_LICENSE]


def log_startup_notice(logger: logging.Logger, app_name: str, version: str | None = None) -> None:
    for line in startup_notice_lines(app_name, version):
        logger.info(line)
