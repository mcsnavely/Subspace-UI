# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import hashlib
import importlib
import json
import logging
import shutil
import sys
import tempfile
import types
import uuid
import zipfile
from pathlib import Path

from PyQt6.QtWidgets import QWidget

from plugins.bundle import archive_source, normalize_installed_manifest, read_bundle, validate_manifest


logger = logging.getLogger(__name__)


class PluginRegistry:
    """Discover only locally admin-installed code; remote descriptors never supply executable code."""

    def __init__(self, directory):
        self.directory = Path(directory).expanduser().resolve()
        self.installed = {}
        self.errors = {}
        self.disabled = set()
        self.pending_keys = set()

    def discover(self):
        self.installed.clear()
        self.errors.clear()
        self.pending_keys.clear()
        if not self.directory.exists():
            return
        for directory in sorted(self.directory.iterdir()):
            if directory.name.startswith(".") or not directory.is_dir() or directory.is_symlink():
                continue
            try:
                manifest = normalize_installed_manifest(
                    json.loads((directory / "plugin.json").read_text(encoding="utf-8")))
                key = manifest["key"]
                if key != directory.name:
                    raise ValueError("Plugin directory does not match its key.")
                self.installed[key] = (manifest, self.load_widget(directory, manifest))
            except Exception as error:
                # Executable third-party imports can raise arbitrary exceptions. Isolate the
                # failed plugin, report it, and retain the traceback instead of aborting startup.
                self.errors[directory.name] = str(error)
                logger.exception("Client plugin %s could not be discovered", directory.name)

    def load_widget(self, directory, manifest):
        client = directory / "client"
        if client.is_symlink() or not client.is_dir():
            raise ValueError("Plugin client directory is missing or unsafe.")
        if any(path.is_symlink() for path in client.rglob("*")):
            raise ValueError("Installed plugin must not contain symbolic links.")
        namespace = "_subspace_plugin_" + hashlib.sha256(str(directory).encode()).hexdigest()
        if namespace not in sys.modules:
            package = types.ModuleType(namespace)
            package.__path__ = [str(client)]
            sys.modules[namespace] = package
        module_name, class_name = manifest["ui"]["component"].split(":")
        try:
            module = importlib.import_module(namespace + "." + module_name)
        except ModuleNotFoundError as error:
            if error.name and error.name.split(".")[0] == "PyQt5":
                raise ValueError("Plugin was built for PyQt5; install a PyQt6 build of this plugin.") from error
            raise
        widget = getattr(module, class_name)
        if not isinstance(widget, type) or not issubclass(widget, QWidget):
            raise ValueError("Plugin UI entry point must be a PyQt6 QWidget subclass.")
        api_version = getattr(widget, "API_VERSION", None)
        if type(api_version) is not int or api_version != 1:
            raise ValueError("Plugin QWidget API_VERSION must be 1.")
        capabilities = getattr(widget, "CAPABILITIES", ())
        if not isinstance(capabilities, (tuple, list, set, frozenset)) or any(
                not isinstance(item, str) for item in capabilities):
            raise ValueError("Plugin CAPABILITIES must be a collection of control identifiers.")
        if not set(manifest["ui"]["controls"]).issubset(capabilities):
            raise ValueError("Plugin UI does not supply its declared controls.")
        return widget

    def resolve(self, descriptor):
        validate_manifest(descriptor)
        key = descriptor.get("key")
        if key in self.disabled:
            raise ValueError("Plugin was uninstalled; restart the UI.")
        if key not in self.installed:
            detail = self.errors.get(key, "Install this server's matching plugin bundle, then restart the UI.")
            raise ValueError(f"Client plugin {key} is unavailable: {detail}")
        local, widget = self.installed[key]
        if (descriptor.get("version") != local["version"] or descriptor.get("ui") != local["ui"]
                or descriptor.get("server") != local["server"] or descriptor.get("actions") != local["actions"]):
            raise ValueError("Server/client plugin versions or UI requirements differ; install a matching bundle.")
        if descriptor.get("active") is False or descriptor.get("pendingRemoval"):
            raise ValueError("Server plugin is not active; restart the server.")
        return widget

    def stage(self, bundle, replace=False):
        manifest = read_bundle(bundle)
        self.directory.mkdir(parents=True, exist_ok=True)
        destination = self.directory / manifest["key"]
        if (destination.exists() or destination.is_symlink()) and not replace:
            raise FileExistsError("Client plugin is already installed; uninstall and restart before replacing it.")
        if destination.is_symlink():
            raise ValueError("Refusing to replace a symbolic-link plugin directory.")
        staging = Path(tempfile.mkdtemp(prefix=".install-", dir=self.directory))
        try:
            with zipfile.ZipFile(archive_source(bundle)) as archive:
                for info in archive.infolist():
                    if info.filename != "plugin.json" and not info.filename.startswith("client/"):
                        continue
                    target = staging / info.filename
                    if info.is_dir():
                        target.mkdir(parents=True, exist_ok=True)
                    else:
                        target.parent.mkdir(parents=True, exist_ok=True)
                        with archive.open(info) as source, target.open("xb") as output:
                            shutil.copyfileobj(source, output)
            return manifest, staging
        except Exception:
            shutil.rmtree(staging)
            raise

    def publish(self, manifest, staging, replace=False):
        destination = self.directory / manifest["key"]
        if destination.is_symlink():
            raise ValueError("Refusing to replace a symbolic-link plugin directory.")
        if destination.exists() and not replace:
            raise FileExistsError("Client plugin destination already exists.")
        backup = self.directory / (".replace-" + uuid.uuid4().hex)
        if destination.exists():
            destination.rename(backup)
        try:
            staging.rename(destination)
        except OSError:
            if backup.exists():
                backup.rename(destination)
            raise
        if backup.exists():
            shutil.rmtree(backup)
        self.pending_keys.add(manifest["key"])

    @property
    def local_keys(self):
        return self.installed.keys() | self.errors.keys() | self.pending_keys

    def uninstall(self, key):
        from plugins.bundle import KEY
        if not isinstance(key, str) or not KEY.fullmatch(key):
            raise ValueError("Invalid client plugin key.")
        directory = self.directory / key
        if directory.is_symlink():
            raise ValueError("Refusing to delete a symbolic-link plugin directory.")
        self.disabled.add(key)
        if directory.exists():
            shutil.rmtree(directory)
        self.installed.pop(key, None)
        self.errors.pop(key, None)
        self.pending_keys.discard(key)

    def data_path(self, key, session):
        # Keep data from two different servers separate, even if their plugin keys match.
        host = f"{session.address}:{session.port}"
        directory = self.directory / key / "data" / hashlib.sha256(host.encode()).hexdigest()
        directory.mkdir(parents=True, exist_ok=True)
        return directory
