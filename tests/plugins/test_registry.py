# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import json
import zipfile

import pytest

from plugins.bundle import build_bundle, read_bundle, validate_manifest
from plugins.registry import PluginRegistry
from plugins.runtime import PluginRuntime


def test_bundle_install_discovery_containment_and_delete(qtbot, tmp_path, plugin_bundle, plugin_manifest):
    runtime = PluginRuntime(tmp_path / "plugins")
    runtime.install_client(plugin_bundle)
    assert not runtime.registry.installed
    restarted = PluginRegistry(tmp_path / "plugins")
    restarted.discover()
    widget_class = restarted.resolve({**plugin_manifest, "active": True})
    from PyQt6.QtWidgets import QWidget
    parent = QWidget()
    qtbot.addWidget(parent)
    widget = widget_class(None, parent)
    assert widget.parent() is parent
    assert widget.label.text() == "Example plugin"
    private_database = restarted.directory / plugin_manifest["key"] / "data" / "private.sqlite"
    private_database.parent.mkdir()
    private_database.write_bytes(b"private plugin data")
    restarted.uninstall(plugin_manifest["key"])
    assert not private_database.exists()
    with pytest.raises(ValueError, match="uninstalled"):
        restarted.resolve(plugin_manifest)


def test_replacing_client_plugin_removes_old_local_data_and_installs_new_bundle(
        tmp_path, plugin_bundle):
    runtime = PluginRuntime(tmp_path / "plugins")
    runtime.install_client(plugin_bundle)
    plugin_dir = runtime.registry.directory / "example.echo"
    old_data = plugin_dir / "data" / "private.db"
    old_data.parent.mkdir()
    old_data.write_text("private")

    runtime.install_client(plugin_bundle, replace_client=True)

    assert (plugin_dir / "client" / "echo.py").is_file()
    assert not old_data.exists()
    assert runtime.registry.pending_keys == {"example.echo"}


def test_discovery_normalizes_legacy_installed_action_permissions(
        tmp_path, plugin_bundle, plugin_manifest):
    runtime = PluginRuntime(tmp_path / "plugins")
    runtime.install_client(plugin_bundle)
    manifest_path = runtime.registry.directory / "example.echo" / "plugin.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["actions"]["ECHO"] = "postMessages"
    manifest_path.write_text(json.dumps(manifest))

    registry = PluginRegistry(tmp_path / "plugins")
    registry.discover()

    assert registry.errors == {}
    assert registry.installed["example.echo"][0]["actions"] == {"ECHO": "connectRemotely"}
    assert registry.resolve({**plugin_manifest, "active": True}).API_VERSION == 1


@pytest.mark.parametrize("mutation", [
    lambda value: value.update(key="../escape"),
    lambda value: value["ui"].update(apiVersion=2),
    lambda value: value["ui"].update(component="not a module"),
    lambda value: value.update(actions={"ANY": "notAPermission"}),
    lambda value: value.update(actions={"ANY": "postMessages"}),
])
def test_manifest_rejects_unsupported_contract(plugin_manifest, mutation):
    mutation(plugin_manifest)
    with pytest.raises(ValueError):
        validate_manifest(plugin_manifest)


@pytest.mark.parametrize("path", ["../escape.py", "client/../../escape.py", "/client/escape.py", r"client\escape.py"])
def test_bundle_rejects_traversal_before_extraction(plugin_bundle, path):
    with zipfile.ZipFile(plugin_bundle, "a") as archive:
        archive.writestr(path, "unsafe")
    with pytest.raises(ValueError, match="unsafe"):
        read_bundle(plugin_bundle)


def test_bundle_rejects_symbolic_links(plugin_bundle):
    link = zipfile.ZipInfo("client/link.py")
    link.external_attr = 0o120777 << 16
    with zipfile.ZipFile(plugin_bundle, "a") as archive:
        archive.writestr(link, "outside")
    with pytest.raises(ValueError, match="symbolic"):
        read_bundle(plugin_bundle)


def test_bad_plugin_import_is_reported_without_breaking_discovery(qtbot, tmp_path, plugin_bundle, plugin_manifest):
    runtime = PluginRuntime(tmp_path / "plugins")
    runtime.install_client(plugin_bundle)
    module = runtime.registry.directory / "example.echo" / "client" / "echo.py"
    module.write_text("raise RuntimeError('broken plugin')", encoding="utf-8")
    runtime.registry.discover()
    assert "example.echo" in runtime.registry.errors
    with pytest.raises(ValueError, match="broken plugin"):
        runtime.registry.resolve(plugin_manifest)


@pytest.mark.parametrize("statement, message", [
    ("from PyQt5 import QtWidgets", "built for PyQt5"),
    ("import PyQt5.QtWidgets", "built for PyQt5"),
    ("import missing_plugin_dependency", "No module named 'missing_plugin_dependency'"),
])
def test_missing_plugin_import_reports_pyqt5_builds(qtbot, tmp_path, plugin_bundle, plugin_manifest, statement, message):
    runtime = PluginRuntime(tmp_path / "plugins")
    runtime.install_client(plugin_bundle)
    module = runtime.registry.directory / "example.echo" / "client" / "echo.py"
    module.write_text(statement, encoding="utf-8")
    runtime.registry.discover()
    assert message in runtime.registry.errors["example.echo"]


def test_server_requirement_and_missing_controls_are_rejected(qtbot, tmp_path, plugin_bundle, plugin_manifest):
    runtime = PluginRuntime(tmp_path / "plugins")
    runtime.install_client(plugin_bundle)
    runtime.registry.discover()
    with pytest.raises(ValueError, match="versions"):
        runtime.registry.resolve({**plugin_manifest, "version": "2.0.0"})
    with pytest.raises(ValueError, match="not active"):
        runtime.registry.resolve({**plugin_manifest, "active": False})
    directory = tmp_path / "second" / "example.echo"
    directory.mkdir(parents=True)
    manifest = json.loads(json.dumps(plugin_manifest))
    manifest["ui"]["controls"].append("ansi-terminal")
    (directory / "plugin.json").write_text(json.dumps(manifest))
    client = directory / "client"
    client.mkdir()
    (client / "echo.py").write_text((runtime.registry.directory / "example.echo" / "client" / "echo.py").read_text())
    registry = PluginRegistry(tmp_path / "second")
    registry.discover()
    assert "declared controls" in registry.errors["example.echo"]


def test_build_bundle_with_shared_installer_format(tmp_path, plugin_manifest):
    manifest = tmp_path / "plugin.json"
    manifest.write_text(json.dumps(plugin_manifest))
    jar = tmp_path / "plugin.jar"
    jar.write_bytes(b"jar")
    client = tmp_path / "client"
    client.mkdir()
    (client / "echo.py").write_text("class EchoWidget: pass")
    output = build_bundle(manifest, jar, client, tmp_path / "plugin.zip")
    assert output.name == "plugin-1.0.0.zip"
    assert read_bundle(output) == plugin_manifest


def test_documented_example_matches_loader_api(qtbot, tmp_path):
    from pathlib import Path
    import shutil
    example = Path(__file__).resolve().parents[2] / "examples" / "plugins" / "echo"
    manifest = validate_manifest(json.loads((example / "plugin.json").read_text()))
    directory = tmp_path / manifest["key"]
    shutil.copytree(example, directory)
    registry = PluginRegistry(tmp_path)
    registry.discover()
    assert not registry.errors
    assert registry.resolve(manifest).API_VERSION == 1


def test_builder_removes_failed_new_output_but_never_overwrites_existing(tmp_path, plugin_manifest):
    manifest = tmp_path / "plugin.json"
    manifest.write_text(json.dumps(plugin_manifest))
    output = tmp_path / "plugin.zip"
    with pytest.raises(FileNotFoundError):
        build_bundle(manifest, tmp_path / "missing.jar", tmp_path / "client", output)
    assert not (tmp_path / "plugin-1.0.0.zip").exists()
    output.write_bytes(b"original")
    with pytest.raises(FileExistsError):
        build_bundle(manifest, tmp_path / "missing.jar", tmp_path / "client", output)
    assert output.read_bytes() == b"original"
