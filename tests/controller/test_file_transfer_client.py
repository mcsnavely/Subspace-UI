# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import hashlib
import threading

import pytest

from controller.services.file_transfer_client import plain_filename, transfer_file


class DownloadServer:
    def __init__(self, content, checksum=None, name="binary.bin"):
        self.content = content
        self.checksum = checksum or hashlib.sha256(content).hexdigest()
        self.name = name
        self.cancelled = False

    def request(self, action, payload):
        if action == "BEGIN_FILE_DOWNLOAD":
            return {"transferId": "download", "name": self.name, "size": len(self.content), "chunkSize": 1024}
        if action == "CANCEL_FILE_DOWNLOAD":
            self.cancelled = True
            return {}
        assert action == "READ_FILE_CHUNK"
        offset = payload["offset"]
        data = self.content[offset:offset + 1024]
        return {"offset": offset, "data": base64.b64encode(data).decode(),
                "done": offset + len(data) == len(self.content), "sha256": self.checksum}


@pytest.mark.parametrize("content", [b"", bytes(range(256)) * 17 + b"tail"])
def test_download_reassembles_exact_bytes_and_filename(tmp_path, content):
    progress = []
    result = transfer_file(DownloadServer(content), False, tmp_path, 1, "",
                           threading.Event(), progress.append)
    assert result.startswith("Downloaded binary.bin")
    assert (tmp_path / "binary.bin").read_bytes() == content
    assert list(tmp_path.iterdir()) == [tmp_path / "binary.bin"]
    assert progress[-1] == 100


def test_download_checksum_failure_never_publishes_partial_file(tmp_path):
    with pytest.raises(ValueError, match="checksum"):
        transfer_file(DownloadServer(b"content", checksum="0" * 64), False, tmp_path, 1, "",
                      threading.Event(), lambda value: None)
    assert list(tmp_path.iterdir()) == []


def test_download_conflict_never_overwrites_local_file(tmp_path):
    target = tmp_path / "binary.bin"
    target.write_bytes(b"existing")
    server = DownloadServer(b"new")
    with pytest.raises(FileExistsError):
        transfer_file(server, False, tmp_path, 1, "", threading.Event(), lambda value: None)
    assert server.cancelled and target.read_bytes() == b"existing"


def test_download_cancellation_cleans_partial_file(tmp_path):
    server = DownloadServer(b"x" * 4096)
    cancelled = threading.Event()
    with pytest.raises(InterruptedError):
        transfer_file(server, False, tmp_path, 1, "", cancelled, lambda value: cancelled.set())
    assert server.cancelled and list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("name", ["../escape", "/absolute", "C:drive", "back\\slash", ".", "..", "\x00"])
def test_untrusted_download_filename_is_rejected(name):
    with pytest.raises(ValueError):
        plain_filename(name)


def test_upload_sends_bounded_ordered_chunks_and_checksum(tmp_path):
    content = bytes(range(256)) * 17 + b"tail"
    source = tmp_path / "binary.bin"
    source.write_bytes(content)
    received = bytearray()

    class UploadServer:
        def request(self, action, payload):
            if action == "BEGIN_FILE_UPLOAD":
                assert payload == {"name": "binary.bin", "size": len(content), "description": "Description"}
                return {"transferId": "upload", "name": "binary.bin", "size": len(content), "chunkSize": 1024}
            if action == "WRITE_FILE_CHUNK":
                assert payload["offset"] == len(received)
                data = base64.b64decode(payload["data"])
                assert 0 < len(data) <= 1024
                received.extend(data)
                return {"offset": len(received)}
            assert action == "COMPLETE_FILE_UPLOAD"
            assert payload["sha256"] == hashlib.sha256(content).hexdigest()
            return {"id": 7}

    result = transfer_file(UploadServer(), True, source, 0, "Description", threading.Event(), lambda value: None)
    assert bytes(received) == content
    assert "awaiting admin review (#7)" in result
