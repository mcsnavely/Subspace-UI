# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import os
from pathlib import Path
import plistlib
import subprocess
import sys
import zipfile

import pytest

from installer import build as module
from installer.core import verify_payload


def test_packaged_source_is_allowlisted_and_excludes_local_credentials(tmp_path):
    archive_path = tmp_path / "ui.zip"
    module.package_sources(module.ROOT, archive_path)
    with zipfile.ZipFile(archive_path) as archive:
        names = archive.namelist()
        assert "SubSpace_Gui_Main.py" in names
        assert "utils/ui_style.py" in names
        assert "installer/wizard.py" in names
        assert "SubSpace_Server_Manager.py" in names
        assert "server_manager/supervisor.py" in names
        assert "server_manager/ui/menu_bar.py" in names
        assert "installer/server_properties.py" in names
        assert "installer/server_property_widgets.py" in names
        assert "color_scheme/brown.properties" in names
        assert "color_scheme/cyberpunk.properties" in names
        assert "color_scheme/tokyo_night.properties" in names
        assert "SubSpace_Theme_Builder.py" in names
        assert "theme_builder/app.py" in names
        assert "theme_builder/README.md" in names
        assert "utils/theme_files.py" in names
        assert "application.properties.example" in names
        assert "application.properties" not in names
        assert not any(name.startswith(("tests/", "examples/", ".git/", "venv")) for name in names)
        assert not any("__pycache__" in name for name in names)


def test_gradle_artifact_is_reported_not_guessed(tmp_path, monkeypatch):
    artifact = tmp_path / "exact-current.jar"
    commands = []

    def run(command, **kwargs):
        commands.append(command)
        assert Path(command[4]).is_file()
        return subprocess.CompletedProcess(command, 0,
                                           f"BUILD SUCCESSFUL\nSUBSPACE_INSTALLER_JAR={artifact}\n"
                                           "SUBSPACE_INSTALLER_VERSION=0.35.2-SNAPSHOT\n", "")

    monkeypatch.setattr(module.subprocess, "run", run)
    assert module.build_server(tmp_path) == (artifact, "0.35.2-SNAPSHOT")
    assert commands[0][-1] == "subspaceInstallerArtifact"


@pytest.mark.parametrize("failure", ["command", "output"])
def test_server_build_failures_are_surfaced(tmp_path, monkeypatch, failure):
    monkeypatch.setattr(module.subprocess, "run", lambda *args, **kwargs:
                        subprocess.CompletedProcess(args, 1 if failure == "command" else 0,
                                                    "build output", "failure"))
    with pytest.raises((subprocess.CalledProcessError, ValueError)):
        module.build_server(tmp_path)


def test_build_embeds_server_client_and_source_without_local_properties(payload, tmp_path, monkeypatch):
    project = tmp_path / "server"
    project.mkdir()
    (project / "gradlew").write_text("wrapper")
    monkeypatch.setattr(module, "validate_java", lambda: Path("/usr/bin/java"))
    monkeypatch.setattr(module, "build_server", lambda project: (payload / "server.jar", "0.35.2-SNAPSHOT"))
    freezes = []
    packaged = []
    installer_bytes = b"executable"

    def freeze(entry, name, work, data, hidden_imports=(), bundle_identifier=None):
        work.mkdir(parents=True)
        freezes.append((entry.name, name))
        if bundle_identifier:
            app = work / f"{name}.app"
            (app / "Contents").mkdir(parents=True)
            with (app / "Contents" / "Info.plist").open("wb") as info:
                plistlib.dump({"CFBundleIdentifier": bundle_identifier}, info)
            return app
        executable = work / name
        executable.write_bytes(installer_bytes if entry.name == "SubSpace_Installer.py" else b"executable")
        if entry.name == "SubSpace_Installer.py":
            embedded = data[1][0]
            manifest = verify_payload(embedded)
            assert manifest["server_artifact"] == "server.jar"
            with zipfile.ZipFile(embedded / "ui.zip") as archive:
                assert "application.properties" not in archive.namelist()
            with zipfile.ZipFile(embedded / "theme-builder.zip") as archive:
                assert archive.namelist() == ["SubSpace-theme-builder"]
            assert (embedded / "server-manager.zip").is_file()
        elif entry.name == "SubSpace_Theme_Builder.py":
            assert [destination for source, destination in data] == ["color_scheme"]
        return executable

    def package_application(app, archive):
        packaged.append(app)
        with (app / "Contents" / "Info.plist").open("rb") as info:
            assert plistlib.load(info)["LSUIElement"] is True
        with zipfile.ZipFile(archive, "w") as target:
            target.writestr(f"{app.name}/Contents/Info.plist", b"<plist/>")

    monkeypatch.setattr(module, "freeze", freeze)
    monkeypatch.setattr(module, "package_application", package_application)
    output = module.build(project, tmp_path / "output")
    assert output.is_file()
    assert output.stat().st_mode & 0o777 == 0o700
    distribution = output.parent / f"SubSpace-0.35.2-SNAPSHOT-{sys.platform}-{os.uname().machine}.zip"
    with zipfile.ZipFile(distribution) as archive:
        assert output.name in archive.namelist()
        assert "README.md" in archive.namelist()
        assert archive.read("THEME_BUILDER.md") == (module.ROOT / "theme_builder" / "README.md").read_bytes()
        assert archive.read("VERSION.txt").decode() == "0.35.2-SNAPSHOT\n"
    assert freezes[0] == ("SubSpace_Gui_Main.py", "SubSpace-client")
    assert freezes[1] == ("SubSpace_Theme_Builder.py", "SubSpace-theme-builder")
    assert freezes[2] == ("SubSpace_Server_Manager.py",
                          "SubSpace Server" if sys.platform == "darwin" else "SubSpace-server-manager")
    assert len(packaged) == (1 if sys.platform == "darwin" else 0)
    assert freezes[3][0] == "SubSpace_Installer.py"
    assert sys.platform in output.name
    assert os.uname().machine in output.name
    unrelated = output.parent / "older-release.zip"
    unrelated.write_bytes(b"keep")
    installer_bytes = b"rebuilt executable"
    assert module.build(project, output.parent) == output
    assert output.read_bytes() == installer_bytes
    assert output.stat().st_mode & 0o777 == 0o700
    with zipfile.ZipFile(distribution) as archive:
        assert archive.read(output.name) == installer_bytes
    assert set(output.parent.iterdir()) == {output, distribution, unrelated}
    assert unrelated.read_bytes() == b"keep"

    original_zip_file = zipfile.ZipFile

    def fail_distribution(path, *args, **kwargs):
        if Path(path).name == distribution.name:
            raise OSError("Could not write distribution")
        return original_zip_file(path, *args, **kwargs)

    installer_bytes = b"unpublished executable"
    with monkeypatch.context() as patch:
        patch.setattr(module.zipfile, "ZipFile", fail_distribution)
        with pytest.raises(OSError, match="Could not write distribution"):
            module.build(project, output.parent)
    assert output.read_bytes() == b"rebuilt executable"
    with zipfile.ZipFile(distribution) as archive:
        assert archive.read(output.name) == b"rebuilt executable"
    assert set(output.parent.iterdir()) == {output, distribution, unrelated}


def test_freezer_arguments_are_native_and_include_only_requested_assets(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(module.subprocess, "run", lambda *args, **kwargs: calls.append((args, kwargs)))
    result = module.freeze(tmp_path / "entry.py", "Test", tmp_path, [(tmp_path / "data", "data")],
                           ["example.module"])
    command = calls[0][0][0]
    assert command[:3] == [sys.executable, "-m", "PyInstaller"]
    assert "--onefile" in command
    assert "--console" in command
    assert "--hidden-import" in command
    assert command[command.index("--hidden-import") + 1] == "example.module"
    assert command[command.index("--add-data") + 1] == f"{tmp_path / 'data'}{os.pathsep}data"
    assert result == tmp_path / "dist" / "Test"


def test_menu_bar_app_freezes_as_a_bundle(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(module.subprocess, "run", lambda *args, **kwargs: calls.append(args[0]))
    result = module.freeze(tmp_path / "entry.py", "SubSpace Server", tmp_path, [],
                           bundle_identifier="app.example")
    assert {"--onedir", "--windowed"} <= set(calls[0])
    assert "--onefile" not in calls[0]
    assert calls[0][calls[0].index("--osx-bundle-identifier") + 1] == "app.example"
    assert result == tmp_path / "dist" / "SubSpace Server.app"


def test_menu_bar_bundle_hides_dock_icon_and_is_resigned_before_archiving(tmp_path, monkeypatch):
    app = tmp_path / "SubSpace Server.app"
    (app / "Contents").mkdir(parents=True)
    with (app / "Contents" / "Info.plist").open("wb") as info:
        plistlib.dump({"CFBundleIdentifier": "app.example", "CFBundleShortVersionString": "0.0.0"}, info)
    module.configure_menu_bar_bundle(app)
    with (app / "Contents" / "Info.plist").open("rb") as info:
        properties = plistlib.load(info)
    assert properties["LSUIElement"] is True
    assert properties["CFBundleIdentifier"] == "app.example"
    assert properties["CFBundleShortVersionString"] == module.MANAGER_VERSION
    calls = []
    monkeypatch.setattr(module.subprocess, "run", lambda *args, **kwargs: calls.append(args[0]))
    module.package_application(app, tmp_path / "manager.zip")
    assert calls == [["codesign", "--force", "--deep", "--sign", "-", str(app)],
                     ["ditto", "-c", "-k", "--keepParent", str(app), str(tmp_path / "manager.zip")]]


def test_menu_bar_app_is_a_single_executable_outside_macos(tmp_path, monkeypatch):
    monkeypatch.setattr(module.sys, "platform", "linux")

    def freeze(entry, name, work, data, hidden_imports=(), bundle_identifier=None):
        assert bundle_identifier is None
        work.mkdir(parents=True)
        (work / name).write_bytes(b"manager")
        return work / name

    monkeypatch.setattr(module, "freeze", freeze)
    module.build_server_manager(tmp_path / "work", tmp_path / "manager.zip")
    with zipfile.ZipFile(tmp_path / "manager.zip") as archive:
        assert archive.read("SubSpace-server-manager") == b"manager"


@pytest.mark.parametrize("missing", ["platform", "dependency", "wrapper"])
def test_build_prerequisite_failures_are_explicit(tmp_path, monkeypatch, missing):
    if missing == "platform":
        monkeypatch.setattr(module.sys, "platform", "unsupported")
    elif missing == "dependency":
        monkeypatch.setattr(module.importlib.util, "find_spec", lambda name: None)
    with pytest.raises((ValueError, RuntimeError, FileNotFoundError)):
        module.build(tmp_path, tmp_path / "output")


@pytest.mark.parametrize("output", [None, "dist", "dist/welcome-feed"])
def test_build_command_line_only_allows_the_repository_dist(tmp_path, monkeypatch, output):
    from unittest.mock import Mock

    build = Mock()
    monkeypatch.setattr(module, "build", build)
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.chdir(tmp_path)
    argv = ["build", "--server-project", str(tmp_path)]
    if output is not None:
        argv.extend(("--output", output))
    monkeypatch.setattr(sys, "argv", argv)
    if output == "dist/welcome-feed":
        with pytest.raises(SystemExit) as error:
            module.main()
        assert error.value.code == 2
        build.assert_not_called()
    else:
        module.main()
        build.assert_called_once_with(tmp_path, tmp_path / "dist")
