# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import argparse
import io
import json
import re
import stat
import zipfile
from pathlib import Path, PurePosixPath


MAX_BUNDLE_BYTES = 32 * 1024 * 1024
MAX_EXPANDED_BYTES = 64 * 1024 * 1024
KEY = re.compile(r"[a-z][a-z0-9]*(?:[.-][a-z0-9]+)*")
IDENTIFIER = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*")
ACTION = re.compile(r"[A-Z][A-Z0-9_]*")
PLUGIN_ACTION_PERMISSION = "connectRemotely"
LEGACY_ACTION_PERMISSIONS = frozenset({
    "superAdmin", "viewProps", "editProps", "viewFeeds", "subscribeFeeds",
    "viewMessages", "postMessages", "userLookup", "connectRemotely",
    "uploadFiles", "downloadFiles", "viewFiles",
})


def validate_manifest(value):
    if not isinstance(value, dict) or type(value.get("schemaVersion")) is not int or value["schemaVersion"] != 1:
        raise ValueError("Plugin manifest schemaVersion must be 1.")
    for name in ("key", "name", "version", "description"):
        if not isinstance(value.get(name), str) or (name != "description" and not value[name].strip()):
            raise ValueError(f"Plugin manifest requires {name}.")
    if not KEY.fullmatch(value["key"]) or len(value["key"]) > 100:
        raise ValueError("Plugin key must be a lowercase, filesystem-safe vendor identifier.")
    server = value.get("server")
    ui = value.get("ui")
    if not isinstance(server, dict) or not isinstance(ui, dict):
        raise ValueError("Plugin manifest requires server and ui descriptors.")
    for descriptor in (server, ui):
        if type(descriptor.get("apiVersion")) is not int or descriptor["apiVersion"] != 1:
            raise ValueError("Plugin API version must be 1.")
    for field in ("provider", "component"):
        if not isinstance(server.get(field), str) or not IDENTIFIER.fullmatch(server[field]):
            raise ValueError(f"Invalid server {field}.")
    component = ui.get("component", "")
    if not isinstance(component, str) or component.count(":") != 1:
        raise ValueError("UI component must be module.path:WidgetClass.")
    module, widget = component.split(":")
    if not IDENTIFIER.fullmatch(module) or not re.fullmatch(r"[A-Za-z_]\w*", widget):
        raise ValueError("Invalid UI component import path.")
    controls = ui.get("controls")
    if not isinstance(controls, list) or any(
            not isinstance(control, str) or not KEY.fullmatch(control) for control in controls):
        raise ValueError("UI controls must be a list of capability identifiers.")
    actions = value.get("actions")
    if not isinstance(actions, dict) or not actions or any(
            not isinstance(action, str) or not ACTION.fullmatch(action)
            or permission != PLUGIN_ACTION_PERMISSION
            for action, permission in actions.items()):
        raise ValueError(f"Every plugin action must map to {PLUGIN_ACTION_PERMISSION}.")
    return value


def normalize_installed_manifest(value):
    actions = value.get("actions") if isinstance(value, dict) else None
    if isinstance(actions, dict) and any(
            permission != PLUGIN_ACTION_PERMISSION for permission in actions.values()):
        if any(not isinstance(permission, str) or permission not in LEGACY_ACTION_PERMISSIONS
               for permission in actions.values()):
            return validate_manifest(value)
        value = {**value, "actions": {
            action: PLUGIN_ACTION_PERMISSION for action in actions
        }}
    return validate_manifest(value)


def validate_member(info):
    path = PurePosixPath(info.filename)
    if (not info.filename or "\\" in info.filename or path.is_absolute()
            or any(part in ("", ".", "..") or ":" in part for part in info.filename.rstrip("/").split("/"))
            or stat.S_ISLNK(info.external_attr >> 16)):
        raise ValueError("Plugin bundle contains an unsafe path or symbolic link.")
    if info.flag_bits & 1:
        raise ValueError("Encrypted plugin bundles are not supported.")
    return path


def archive_source(bundle):
    return io.BytesIO(bundle) if isinstance(bundle, bytes) else bundle


def versioned_output_path(output, version):
    output = Path(output)
    safe_version = re.sub(r"[^A-Za-z0-9._+-]+", "_", version).strip("._+-")
    if not safe_version:
        raise ValueError("Plugin version cannot be used in a distribution filename.")
    suffix = "-" + safe_version
    stem = output.stem if output.stem.endswith(suffix) else output.stem + suffix
    return output.with_name(stem + output.suffix)


def read_bundle(path):
    size = len(path) if isinstance(path, bytes) else Path(path).stat().st_size
    if size > MAX_BUNDLE_BYTES:
        raise ValueError("Plugin bundle exceeds the 32 MiB limit.")
    with zipfile.ZipFile(archive_source(path)) as archive:
        infos = archive.infolist()
        if len(infos) > 4096 or sum(info.file_size for info in infos) > MAX_EXPANDED_BYTES:
            raise ValueError("Plugin bundle expands beyond its size/file-count limit.")
        names = set()
        for info in infos:
            member = validate_member(info)
            if info.filename in names:
                raise ValueError("Plugin bundle contains duplicate entries.")
            names.add(info.filename)
            if not (info.filename == "plugin.json" or member.parts[0] in ("client", "server")):
                raise ValueError("Plugin bundle contains an unsupported top-level entry.")
        if not {"plugin.json", "server/plugin.jar"}.issubset(names):
            raise ValueError("Plugin bundle requires plugin.json and server/plugin.jar.")
        if archive.getinfo("plugin.json").file_size > 65536:
            raise ValueError("Plugin manifest exceeds 64 KiB.")
        manifest = validate_manifest(json.loads(archive.read("plugin.json")))
        module = manifest["ui"]["component"].split(":")[0].replace(".", "/")
        if not ({f"client/{module}.py", f"client/{module}/__init__.py"} & names):
            raise ValueError("Plugin bundle does not contain the declared Python UI module.")
        return manifest


def build_bundle(manifest_path, jar_path, client_path, output):
    manifest = validate_manifest(json.loads(Path(manifest_path).read_text(encoding="utf-8")))
    requested_output = Path(output)
    output = versioned_output_path(requested_output, manifest["version"])
    if requested_output.exists() or output.exists():
        raise FileExistsError(f"Plugin bundle output already exists: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    sources = sorted(Path(client_path).rglob("*"))
    archive = zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED)
    try:
        with archive:
            archive.writestr("plugin.json", json.dumps(manifest))
            archive.write(jar_path, "server/plugin.jar")
            for path in sources:
                if path.is_symlink():
                    raise ValueError("Client plugin sources must not contain symbolic links.")
                if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
                    archive.write(path, "client/" + path.relative_to(client_path).as_posix())
        read_bundle(output)
    except Exception:
        output.unlink()
        raise
    return output


def main():
    parser = argparse.ArgumentParser(description="Build a single SubSpace server/client plugin installer bundle.")
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--jar", required=True)
    parser.add_argument("--client", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    print(build_bundle(args.manifest, args.jar, args.client, args.output))


if __name__ == "__main__":
    main()
