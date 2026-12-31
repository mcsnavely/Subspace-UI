# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import hashlib
import json
import os
import queue
import stat
import tempfile
import threading
from pathlib import Path
from uuid import uuid4

from controller.services.messaging.MessageCreator import MessageCreator
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from utils.utilities import decode, decode_and_parse


TRANSFER_ACTIONS = (
    "GET_FILE_TRANSFER_SETTINGS", "UPDATE_FILE_TRANSFER_SETTINGS",
    "BEGIN_FILE_DOWNLOAD", "READ_FILE_CHUNK", "CANCEL_FILE_DOWNLOAD",
    "BEGIN_FILE_UPLOAD", "WRITE_FILE_CHUNK", "COMPLETE_FILE_UPLOAD", "CANCEL_FILE_UPLOAD",
    "GET_PENDING_UPLOADS", "PUBLISH_FILE_UPLOAD", "DELETE_FILE_UPLOAD", "BEGIN_UPLOAD_REVIEW_DOWNLOAD",
)


class FileTransferClient:
    """Blocking, correlated requests used only by file worker threads."""

    def __init__(self, network, *, component="FileComponent", actions=None):
        self.network = network
        self.component = component
        self.pending = {}
        self.lock = threading.Lock()
        for action in (("GET_FILE_ENTRIES", *TRANSFER_ACTIONS) if actions is None else actions):
            network.add_message_listener(
                MessageMatcherBuilder(False).having("targetAction", action).build(), self.receive)

    def receive(self, raw):
        response = json.loads(raw)
        with self.lock:
            pending = self.pending.get(response.get("requestId"))
        if pending is not None and pending[0] == response.get("targetAction"):
            pending[1].put(response)

    def request(self, action, payload=None):
        request_id = str(uuid4())
        result = queue.Queue()
        with self.lock:
            self.pending[request_id] = (action, result)
        try:
            message = MessageCreator.create_socket_message(
                request_id, self.component, action, "" if payload is None else json.dumps(payload))
            self.network.send_bytes(message)
            try:
                response = result.get(timeout=15)
            except queue.Empty as error:
                raise TimeoutError(f"{action} timed out; reload before retrying.") from error
            if response.get("responseCode") != "OK":
                raise ValueError(response.get("errorMessage") or decode(response.get("payload"))
                                 or response.get("responseCode", "File request failed"))
            return decode_and_parse(response["payload"])
        finally:
            with self.lock:
                self.pending.pop(request_id, None)


def plain_filename(name):
    if not isinstance(name, str) or not name.strip() or name in (".", "..") or any(
            char in name for char in ("/", "\\", ":")) or any(ord(char) < 32 or ord(char) == 127 for char in name):
        raise ValueError("The server returned an unsafe filename.")
    return name


def transfer_file(client, upload, path, entry_id, description, cancelled, progress,
                  download_action="BEGIN_FILE_DOWNLOAD"):
    transfer_id = None
    temporary = None
    stream = None
    try:
        if upload:
            if not Path(path).is_file():
                raise ValueError("Choose a regular local file to upload.")
            stream = Path(path).open("rb")
            attributes = os.fstat(stream.fileno())
            if not stat.S_ISREG(attributes.st_mode):
                raise ValueError("Choose a regular local file to upload.")
            size = attributes.st_size
            local_name = plain_filename(Path(path).name)
            info = client.request("BEGIN_FILE_UPLOAD", {
                "name": local_name, "size": size, "description": description})
        else:
            directory = Path(path).expanduser().resolve(strict=True)
            if not directory.is_dir():
                raise ValueError("Download path must be an existing directory.")
            info = client.request(download_action, {"id": entry_id})
        transfer_id = info["transferId"]
        name = plain_filename(info["name"])
        if upload and (name != local_name or info["size"] != size):
            raise ValueError("Server changed the upload filename or size.")
        chunk_size = info["chunkSize"]
        size = info["size"]
        if type(chunk_size) is not int or not 1024 <= chunk_size <= 1048576 or type(size) is not int or size < 0:
            raise ValueError("Invalid transfer size returned by server.")
        if not upload:
            destination = directory / name
            if destination.exists():
                raise FileExistsError(f"Download already exists: {destination}")
            fd, temporary = tempfile.mkstemp(prefix=".subspace-download-", suffix=".part", dir=directory)
            stream = os.fdopen(fd, "wb")
        digest = hashlib.sha256()
        offset = 0
        while True:
            if cancelled.is_set():
                raise InterruptedError("File transfer cancelled.")
            if upload:
                if offset == size:
                    if stream.read(1):
                        raise ValueError("Local file changed during upload.")
                    result = client.request("COMPLETE_FILE_UPLOAD", {
                        "transferId": transfer_id, "sha256": digest.hexdigest()})
                    transfer_id = None
                    progress(100)
                    return f"Uploaded {name}; awaiting admin review (#{result['id']})."
                data = stream.read(min(chunk_size, size - offset))
                if not data:
                    raise ValueError("Local file changed during upload.")
                result = client.request("WRITE_FILE_CHUNK", {
                    "transferId": transfer_id, "offset": offset,
                    "data": base64.b64encode(data).decode("ascii")})
                if result["offset"] != offset + len(data):
                    raise ValueError("Server acknowledged an incorrect upload offset.")
            else:
                result = client.request("READ_FILE_CHUNK", {"transferId": transfer_id, "offset": offset})
                data = base64.b64decode(result["data"], validate=True)
                if result["offset"] != offset or len(data) > chunk_size or offset + len(data) > size:
                    raise ValueError("Server returned an invalid download chunk.")
                if not data and offset != size:
                    raise ValueError("Server returned an empty download chunk.")
                if type(result["done"]) is not bool or result["done"] != (offset + len(data) == size):
                    raise ValueError("Server returned an invalid download completion flag.")
                stream.write(data)
            digest.update(data)
            offset += len(data)
            progress(int(offset * 100 // size) if size else 100)
            if not upload and result["done"]:
                transfer_id = None
                if offset != size or digest.hexdigest() != result["sha256"]:
                    raise ValueError("Downloaded file failed size/checksum verification.")
                stream.flush()
                os.fsync(stream.fileno())
                stream.close()
                stream = None
                os.link(temporary, destination)  # Atomic publication without overwriting an existing file.
                os.unlink(temporary)
                temporary = None
                return f"Downloaded {name} to {directory}."
    finally:
        if stream is not None:
            stream.close()
        if temporary is not None:
            os.unlink(temporary)
        if transfer_id is not None:
            client.request("CANCEL_FILE_UPLOAD" if upload else "CANCEL_FILE_DOWNLOAD",
                           {"transferId": transfer_id})
