import base64
import json
from datetime import datetime


def encode(value: str) -> str:
    if value is None or value == '':
        return ""
    encoded_value = base64.b64encode(value.encode("utf-8"))
    return encoded_value.decode("utf-8")


def decode(value) -> str:
    if value is None or len(value) == 0:
        return ""
    decoded_value = base64.b64decode(value)
    return decoded_value.decode("utf-8")


def decode_and_parse(value):
    if value is None or len(value) == 0:
        return {}
    decoded_value = base64.b64decode(value)
    if decoded_value is None or len(decoded_value) == 0:
        return {}
    return json.loads(decoded_value)


def extract_id_from_label(label_text):
    return label_text.split(":")[0].strip(" ")


def build_id_name_label(object_id, name):
    return object_id + ": " + name


def get_now_timestamp():
    return datetime.now().strftime("%m/%d/%Y, %H:%M:%S")
