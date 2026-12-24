import os
from pathlib import Path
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
        assert "installer/runtime_manager.py" in names
        assert "installer/runtime_ui.py" in names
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

    def freeze(entry, name, work, data, hidden_imports=()):
        work.mkdir(parents=True)
        executable = work / name
        executable.write_bytes(b"executable")
        freezes.append((entry.name, name))
        if entry.name == "SubSpace_Installer.py":
            embedded = data[1][0]
            manifest = verify_payload(embedded)
            assert manifest["server_artifact"] == "server.jar"
            with zipfile.ZipFile(embedded / "ui.zip") as archive:
                assert "application.properties" not in archive.namelist()
            with zipfile.ZipFile(embedded / "theme-builder.zip") as archive:
                assert archive.namelist() == ["SubSpace-theme-builder"]
        elif entry.name == "SubSpace_Theme_Builder.py":
            assert [destination for source, destination in data] == ["color_scheme"]
        return executable

    monkeypatch.setattr(module, "freeze", freeze)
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
    assert freezes[2][0] == "SubSpace_Installer.py"
    assert sys.platform in output.name
    assert os.uname().machine in output.name
    with pytest.raises(FileExistsError):
        module.build(project, tmp_path / "output")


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


@pytest.mark.parametrize("missing", ["platform", "dependency", "wrapper"])
def test_build_prerequisite_failures_are_explicit(tmp_path, monkeypatch, missing):
    if missing == "platform":
        monkeypatch.setattr(module.sys, "platform", "unsupported")
    elif missing == "dependency":
        monkeypatch.setattr(module.importlib.util, "find_spec", lambda name: None)
    with pytest.raises((ValueError, RuntimeError, FileNotFoundError)):
        module.build(tmp_path, tmp_path / "output")


def test_build_command_line_dispatches_explicit_paths(tmp_path, monkeypatch):
    from unittest.mock import Mock

    build = Mock()
    monkeypatch.setattr(module, "build", build)
    monkeypatch.setattr(sys, "argv", ["build", "--server-project", str(tmp_path), "--output", str(tmp_path / "out")])
    module.main()
    build.assert_called_once_with(tmp_path, tmp_path / "out")
