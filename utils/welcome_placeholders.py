# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import binascii
import re
from typing import Mapping

# Mirrors the server's WelcomeComponent placeholder syntax: {{Name}} with optional inner whitespace.
PLACEHOLDER_PATTERN = re.compile(r"\{\{\s*([^{}\s]+)\s*}}")


def substitute_placeholders(content: str | None, values: Mapping[str, str] | None) -> str:
    """Replace {{Name}} placeholders with their values; unknown placeholders are left unchanged."""
    if not content:
        return content or ""
    if not values:
        return content

    def replace(match: re.Match) -> str:
        name = match.group(1)
        return str(values[name]) if name in values else match.group(0)

    return PLACEHOLDER_PATTERN.sub(replace, content)


def placeholder_token(name: str) -> str:
    return "{{" + name + "}}"


_IMAGE_SIGNATURES = (
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
    (b"BM", "image/bmp"),
)
_DATA_URI_PATTERN = re.compile(r"^data:(image/[\w.+-]+);base64,", re.IGNORECASE)


def image_mime_type(value: str | None) -> str | None:
    """Return the image MIME type if value is a base64-encoded image (raw or data: URI), otherwise None."""
    if not value:
        return None
    value = value.strip()
    data_uri = _DATA_URI_PATTERN.match(value)
    if data_uri:
        return data_uri.group(1).lower()
    head = re.sub(r"\s+", "", value[:64])
    head = head[:len(head) - len(head) % 4]
    try:
        raw = base64.b64decode(head, validate=True)
    except (binascii.Error, ValueError):
        return None
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    for signature, mime in _IMAGE_SIGNATURES:
        if raw.startswith(signature):
            return mime
    return None


def image_bytes(value: str) -> bytes:
    value = value.strip()
    data_uri = _DATA_URI_PATTERN.match(value)
    if data_uri:
        value = value[data_uri.end():]
    return base64.b64decode(re.sub(r"\s+", "", value))


def placeholder_insert_text(name: str, value: str | None, is_html: bool) -> str:
    """Text to insert for a placeholder; HTML image placeholders become an inline <img> tag."""
    mime = image_mime_type(value) if is_html else None
    if mime is None:
        return placeholder_token(name)
    if _DATA_URI_PATTERN.match(value.strip()):
        src = placeholder_token(name)
    else:
        src = f"data:{mime};base64,{placeholder_token(name)}"
    return f'<img src="{src}" alt="{name}"/>'


# An <img src="..."> whose source is an image placeholder, with or without a data: prefix.
IMAGE_SRC_PLACEHOLDER_PATTERN = re.compile(
    r"""(src\s*=\s*["'])(?:data:image/[\w.+-]+;base64,)?\{\{\s*([^{}\s]+)\s*}}""", re.IGNORECASE)


def replace_image_sources(content: str, sources: Mapping[str, str]) -> str:
    """Point <img> sources that use an image placeholder at the given URLs (used to preview cached images)."""
    def replace(match: re.Match) -> str:
        name = match.group(2)
        return match.group(1) + sources[name] if name in sources else match.group(0)

    return IMAGE_SRC_PLACEHOLDER_PATTERN.sub(replace, content)
