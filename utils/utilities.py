import base64
import json
import re
from datetime import datetime
from typing import Any

_base64_pattern = re.compile("^([A-Za-z0-9+/]{4})*([A-Za-z0-9+/]{4}|[A-Za-z0-9+/]{3}=|[A-Za-z0-9+/]{2}==)$")


def is_base64_encoded(s) -> bool:
    if not isinstance(s, str):
        return False
    if not s or len(s) < 1:
        return False
    else:
        return _base64_pattern.fullmatch(s) is not None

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


def decode_and_parse(value:str) -> Any:
    print("DECODING start")
    if type(value) is not str:
        print("ERROR value is not a string")
        return value

    if value is None or len(value) == 0:
        return {}

    print(f"value is not none or empty string: {value}")
    decoded_value = value
    while is_base64_encoded(decoded_value):
        print("DECODING...")
        decoded_value = base64.b64decode(decoded_value)
        decoded_value = decoded_value.decode("utf-8")

    print(f"value is now: {decoded_value}")
    if decoded_value is None or len(decoded_value) == 0:
        return {}
    return json.loads(decoded_value)


def extract_id_from_label(label_text):
    return label_text.split(":")[0].strip(" ")


def build_id_name_label(object_id, name):
    return object_id + ": " + name


def get_now_timestamp():
    return datetime.now().strftime("%m/%d/%Y, %H:%M:%S")
