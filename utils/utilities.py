from datetime import datetime


def extract_id_from_label(label_text):
    return label_text.split(":")[0].strip(" ")


def build_id_name_label(object_id, name):
    return object_id + ": " + name


def get_now_timestamp():
    return datetime.now().strftime("%m/%d/%Y, %H:%M:%S")
