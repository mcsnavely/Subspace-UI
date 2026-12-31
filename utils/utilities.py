# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import binascii
import json
import re
from datetime import datetime
from typing import Any

_base64_pattern = re.compile(r"[A-Za-z0-9+/]*={0,2}")


def is_base64_encoded(s) -> bool:
    if not isinstance(s, str):
        return False
    return bool(s) and len(s) % 4 == 0 and _base64_pattern.fullmatch(s) is not None

def encode(value: str) -> str:
    if value is None or value == '':
        return ""
    encoded_value = base64.b64encode(value.encode("utf-8"))
    return encoded_value.decode("utf-8")


def decode(value) -> str:
    if value is None or len(value) == 0:
        return ""
    decoded_value = value
    while is_base64_encoded(decoded_value):
        print("DECODING (only)...")
        decoded_value = base64.b64decode(decoded_value)
        decoded_value = decoded_value.decode("utf-8")
    return decoded_value


def decode_error_text(payload):
    """Server error payloads are usually base64 text; keep the raw value when it is not."""
    if not isinstance(payload, str) or not payload:
        return payload
    try:
        text = base64.b64decode(payload, validate=True).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError):
        return payload
    return text if text.isprintable() else payload


def decode_and_parse(value:str) -> Any:
    if type(value) is not str:
        return value

    if value is None or len(value) == 0:
        return {}

    decoded_value = value
    while is_base64_encoded(decoded_value):
        decoded_value = base64.b64decode(decoded_value)
        decoded_value = decoded_value.decode("utf-8")

    if decoded_value is None or len(decoded_value) == 0:
        return {}
    return json.loads(decoded_value)


def extract_id_from_label(label_text):
    return label_text.split(":")[0].strip(" ")


def build_id_name_label(object_id, name):
    return object_id + ": " + name


def get_now_timestamp():
    return datetime.now().strftime("%m/%d/%Y, %H:%M:%S")
