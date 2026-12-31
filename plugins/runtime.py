# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import hashlib
import logging
import shutil
import sys
import threading
from pathlib import Path

from PyQt6 import QtCore, QtWidgets

from controller.services.file_transfer_client import FileTransferClient
from plugins.bundle import MAX_BUNDLE_BYTES
from plugins.registry import PluginRegistry


MANAGEMENT_ACTIONS = (
    "GET_PLUGINS", "BEGIN_INSTALL", "WRITE_INSTALL_CHUNK",
    "COMPLETE_INSTALL", "CANCEL_INSTALL", "DISCARD_PLUGIN_UPLOADS", "UNINSTALL_PLUGIN",
)


class PluginWorker(QtCore.QThread):
    succeeded = QtCore.pyqtSignal(object)
    failed = QtCore.pyqtSignal(str)

    def __init__(self, operation, parent):
        super().__init__(parent)
        self.operation = operation

    def run(self):
        try:
            self.succeeded.emit(self.operation())
        except Exception as error:
            # User-installed code can raise arbitrary exceptions; surface the failure
            # at the plugin boundary and keep it from escaping a Qt callback.
            import logging
            logging.getLogger(__name__).exception("Plugin operation failed")
            self.failed.emit(f"{type(error).__name__}: {error}")


class PluginTasks(QtCore.QObject):
    def __init__(self, parent=None):
        # Requests may outlive a tab being closed. The application owns threads
        # until they finish; widget-bound result slots disconnect on deletion.
        super().__init__(QtWidgets.QApplication.instance())
        self.workers = set()
        QtWidgets.QApplication.instance().aboutToQuit.connect(self.wait)

    def submit(self, operation, success, failure):
        worker = PluginWorker(operation, self)
        self.workers.add(worker)
        worker.succeeded.connect(success)
        worker.failed.connect(failure)
        worker.finished.connect(lambda: self.finished(worker))
        worker.start()
        return worker

    def finished(self, worker):
        self.workers.discard(worker)
        worker.deleteLater()

    def wait(self):
        for worker in tuple(self.workers):
            worker.wait()


class PluginRuntime:
    def __init__(self, directory):
        self.registry = PluginRegistry(directory)
        self.registry.discover()
        self.clients = {}
        self.lock = threading.Lock()

    def client(self, network):
        with self.lock:
            if network not in self.clients:
                self.clients[network] = FileTransferClient(
                    network, component="PluginComponent", actions=MANAGEMENT_ACTIONS)
            return self.clients[network]

    def install(self, network, path, replace_client=False):
        bundle = self.read_installer(path)
        manifest, staging = self.registry.stage(bundle, replace=replace_client)
        client = self.client(network)
        transfer_id = None
        try:
            info = client.request("BEGIN_INSTALL", {
                "key": manifest["key"], "totalSize": len(bundle), "sha256": hashlib.sha256(bundle).hexdigest()})
            transfer_id = info["transferId"]
            chunk_size = info["chunkSize"]
            if type(chunk_size) is not int or not 1024 <= chunk_size <= 1048576:
                raise ValueError("Invalid plugin install chunk size.")
            for offset in range(0, len(bundle), chunk_size):
                chunk = bundle[offset:offset + chunk_size]
                response = client.request("WRITE_INSTALL_CHUNK", {
                    "transferId": transfer_id, "offset": offset,
                    "content": base64.b64encode(chunk).decode("ascii")})
                if response["offset"] != offset + len(chunk):
                    raise ValueError("Server acknowledged an incorrect plugin upload offset.")
            result = client.request("COMPLETE_INSTALL", {"transferId": transfer_id})
            transfer_id = None
            if result.get("plugin", {}).get("key") != manifest["key"]:
                raise ValueError("Server acknowledged the wrong plugin.")
            try:
                self.registry.publish(manifest, staging, replace=replace_client)
            except OSError as error:
                raise OSError("Server plugin is installed, but local publication failed. "
                              "Use Install Client Only with the same bundle before restarting: " + str(error)) from error
            return result
        finally:
            if staging.exists():
                shutil.rmtree(staging)
            if transfer_id is not None:
                original_error = sys.exception()
                try:
                    client.request("CANCEL_INSTALL", {"transferId": transfer_id})
                except (ValueError, TimeoutError, OSError) as error:
                    if original_error is None:
                        raise
                    logging.getLogger(__name__).exception("Plugin install cancellation failed")
                    original_error.add_note(f"Install cancellation also failed: {error}")

    def install_client(self, path, replace_client=False):
        manifest, staging = self.registry.stage(self.read_installer(path), replace=replace_client)
        try:
            self.registry.publish(manifest, staging, replace=replace_client)
        finally:
            if staging.exists():
                shutil.rmtree(staging)
        return {"restartRequired": True, "plugin": manifest}

    def discard_plugin_uploads(self, network, key):
        result = self.client(network).request("DISCARD_PLUGIN_UPLOADS", {"key": key})
        if not isinstance(result, dict) or type(result.get("discarded")) is not int:
            raise ValueError("The server returned an invalid unfinished-upload cleanup result.")
        return result

    @staticmethod
    def read_installer(path):
        with Path(path).open("rb") as source:
            bundle = source.read(MAX_BUNDLE_BYTES + 1)
        if len(bundle) > MAX_BUNDLE_BYTES:
            raise ValueError("Plugin bundle exceeds the 32 MiB limit.")
        return bundle

    def uninstall(self, network, key, *, server=True, client=True):
        if not (server or client):
            raise ValueError("Select at least one plugin removal target.")
        result = (self.client(network).request("UNINSTALL_PLUGIN", {"key": key, "confirmDeleteData": True})
                  if server else None)
        if client:
            try:
                self.registry.uninstall(key)
            except (OSError, ValueError) as error:
                if server:
                    raise ValueError(f"Server plugin removal is scheduled, but local removal failed: {error}") from error
                raise
        return result


class PluginContext(PluginTasks):
    """Containable-widget API: request results and errors are delivered on the GUI thread."""

    response = QtCore.pyqtSignal(str, object)
    error = QtCore.pyqtSignal(str, str)

    def __init__(self, session, descriptor, registry, parent):
        super().__init__(parent)
        self.session_id = session.id
        self.descriptor = descriptor
        self.data_path = registry.data_path(descriptor["key"], session)
        self.client = FileTransferClient(session.network, component=descriptor["server"]["component"],
                                         actions=tuple(descriptor["actions"]))

    def request(self, action, payload=None):
        if action not in self.descriptor["actions"]:
            self.error.emit(action, "Action is not declared by this plugin.")
            return
        self.submit(lambda: self.client.request(action, payload),
                    lambda result: self.response.emit(action, result),
                    lambda message: self.error.emit(action, message))
