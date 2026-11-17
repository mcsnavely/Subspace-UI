from typing import BinaryIO


DEFAULT_LOG_SIZE_BYTES = 5 * 1024 * 1024


def tail_text_to_bytes(text: str, limit: int) -> str:
    return text.encode("utf-8")[-limit:].decode("utf-8", errors="ignore")


def append_bounded_log(stream: BinaryIO, data: bytes, limit: int) -> None:
    if limit <= 0:
        raise ValueError("Log size limit must be greater than zero.")
    stream.seek(0, 2)
    stream.write(data)
    if stream.tell() > limit:
        keep_bytes = max(1, limit * 4 // 5)
        stream.seek(-keep_bytes, 2)
        tail = stream.read()
        stream.seek(0)
        stream.write(tail)
        stream.truncate()
    stream.flush()
