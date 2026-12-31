# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import argparse
import hashlib
import importlib.util
import json
import logging
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile
import zipfile

from installer.core import MANAGER_EXECUTABLE, PAYLOAD_FILES, validate_java
from server_manager import __version__ as MANAGER_VERSION
from server_manager.paths import APP_NAME as MANAGER_NAME, MANAGER_ENTRY


logger = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parent.parent
SOURCE_PACKAGES = ("controller", "model", "view", "tools", "utils", "plugins", "installer", "theme_builder",
                   "server_manager")
SOURCE_FILES = ("SubSpace_Gui_Main.py", "SubSpace_Theme_Builder.py", MANAGER_ENTRY, "application_context.py",
                "config.py",
                "requirements.txt", "application.properties.example", "README.md", "installer/README.md",
                "theme_builder/README.md")


def client_sources(root):
    root = Path(root)
    paths = [root / name for name in SOURCE_FILES]
    for package in SOURCE_PACKAGES:
        paths.extend(sorted((root / package).rglob("*.py")))
    paths.extend(sorted((root / "color_scheme").glob("*.properties")))
    for path in paths:
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Missing or symlinked client source: {path.relative_to(root)}")
        if "__pycache__" in path.parts:
            continue
        yield path


def package_sources(root, target):
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in client_sources(root):
            archive.write(path, path.relative_to(root).as_posix())


MANAGER_BUNDLE_IDENTIFIER = "app.mikoshi.subspace.servermanager"


def freeze(entry, name, work, data, hidden_imports=(), bundle_identifier=None):
    """Freeze one entry point: a single console executable, or a macOS .app when a bundle ID is given."""
    packaging = (["--onedir", "--windowed", "--osx-bundle-identifier", bundle_identifier]
                 if bundle_identifier else ["--onefile", "--console"])
    command = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", *packaging,
               "--name", name, "--distpath", str(work / "dist"),
               "--workpath", str(work / "work"), "--specpath", str(work / "spec"),
               "--paths", str(ROOT)]
    for source, destination in data:
        command.extend(["--add-data", f"{source}{os.pathsep}{destination}"])
    for module in hidden_imports:
        command.extend(["--hidden-import", module])
    command.append(str(entry))
    subprocess.run(command, cwd=ROOT, check=True)
    return work / "dist" / (f"{name}.app" if bundle_identifier else name)


def configure_menu_bar_bundle(app):
    """Hide the Dock icon (menu-bar only) and stamp the manager version into Info.plist."""
    info = app / "Contents" / "Info.plist"
    with info.open("rb") as source:
        properties = plistlib.load(source)
    properties.update({"LSUIElement": True, "CFBundleDisplayName": MANAGER_NAME,
                       "CFBundleShortVersionString": MANAGER_VERSION, "CFBundleVersion": MANAGER_VERSION,
                       "LSMinimumSystemVersion": "13.0"})
    with info.open("wb") as target:
        plistlib.dump(properties, target)


def package_application(app, archive):
    # Editing Info.plist invalidates PyInstaller's ad-hoc signature; macOS refuses to launch it unsigned.
    subprocess.run(["codesign", "--force", "--deep", "--sign", "-", str(app)], check=True, timeout=600)
    subprocess.run(["ditto", "-c", "-k", "--keepParent", str(app), str(archive)], check=True, timeout=600)


def build_server_manager(work, archive):
    if sys.platform == "darwin":
        app = freeze(ROOT / MANAGER_ENTRY, MANAGER_NAME, work, [], bundle_identifier=MANAGER_BUNDLE_IDENTIFIER)
        configure_menu_bar_bundle(app)
        package_application(app, archive)
        return
    executable = freeze(ROOT / MANAGER_ENTRY, MANAGER_EXECUTABLE, work, [])
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as target:
        target.write(executable, MANAGER_EXECUTABLE)


def build_server(server_project):
    # Ask Gradle for bootJar's actual output instead of guessing among old JARs.
    with tempfile.TemporaryDirectory(prefix="subspace-gradle-") as temporary:
        init_script = Path(temporary) / "installer.gradle"
        init_script.write_text("""
gradle.projectsEvaluated {
    rootProject.tasks.register('subspaceInstallerArtifact') {
        dependsOn rootProject.tasks.named('bootJar')
        doLast {
            println('SUBSPACE_INSTALLER_JAR=' +
                rootProject.tasks.named('bootJar').get().archiveFile.get().asFile.absolutePath)
            println('SUBSPACE_INSTALLER_VERSION=' + rootProject.version)
        }
    }
}
""", encoding="utf-8")
        result = subprocess.run(
            [str(server_project / "gradlew"), "--no-daemon", "--console=plain",
             "--init-script", str(init_script), "subspaceInstallerArtifact"],
            cwd=server_project, capture_output=True, text=True, timeout=600)
        if result.returncode:
            logger.error("Server build failed:\n%s\n%s", result.stdout, result.stderr)
            result.check_returncode()
        artifacts = [line.removeprefix("SUBSPACE_INSTALLER_JAR=")
                     for line in result.stdout.splitlines() if line.startswith("SUBSPACE_INSTALLER_JAR=")]
        versions = [line.removeprefix("SUBSPACE_INSTALLER_VERSION=")
                    for line in result.stdout.splitlines() if line.startswith("SUBSPACE_INSTALLER_VERSION=")]
        if len(artifacts) != 1 or len(versions) != 1 or not versions[0].strip():
            raise ValueError("Gradle did not report exactly one bootJar artifact and project version.")
        return Path(artifacts[0]), versions[0].strip()


def build(server_project, output):
    if sys.platform not in ("darwin", "linux"):
        raise ValueError("Build the installer on macOS or Linux for the same OS and architecture.")
    if importlib.util.find_spec("PyInstaller") is None:
        raise RuntimeError("Install the packaging dependencies: python -m pip install -r requirements-installer.txt")
    server_project = Path(server_project).expanduser().resolve()
    output = Path(output).expanduser().absolute()
    wrapper = server_project / "gradlew"
    if not wrapper.is_file():
        raise FileNotFoundError("The server project must contain its Gradle wrapper.")
    validate_java()
    logger.info("Building the server bootJar.")
    jar, version = build_server(server_project)
    with zipfile.ZipFile(jar) as archive:
        for name in ("create", "load"):
            archive.getinfo(f"BOOT-INF/classes/script/init_db_{name}.sql")
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="subspace-package-") as temporary:
        work = Path(temporary)
        payload = work / "payload"
        payload.mkdir()
        logger.info("Freezing the Python/Qt client.")
        client = freeze(ROOT / "SubSpace_Gui_Main.py", "SubSpace-client", work / "client",
                        [(ROOT / "color_scheme", "color_scheme")])
        # Keep the native executable opaque to the outer freezer. On macOS,
        # PyInstaller otherwise rewrites its signature and invalidates checksums.
        with zipfile.ZipFile(payload / "client.zip", "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.write(client, "SubSpace-client")
        logger.info("Freezing the PyQt theme builder.")
        theme_builder = freeze(ROOT / "SubSpace_Theme_Builder.py", "SubSpace-theme-builder",
                               work / "theme-builder", [(ROOT / "color_scheme", "color_scheme")])
        with zipfile.ZipFile(payload / "theme-builder.zip", "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.write(theme_builder, "SubSpace-theme-builder")
        logger.info("Freezing the SubSpace Server menu-bar app.")
        build_server_manager(work / "server-manager", payload / "server-manager.zip")
        shutil.copyfile(jar, payload / "server.jar")
        package_sources(ROOT, payload / "ui.zip")
        checksums = {}
        for name in PAYLOAD_FILES:
            with (payload / name).open("rb") as source:
                checksums[name] = hashlib.file_digest(source, "sha256").hexdigest()
        manifest = {"platform": sys.platform, "architecture": os.uname().machine,
                    "server_artifact": jar.name, "sha256": checksums}
        (payload / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        name = f"SubSpace-Installer-{sys.platform}-{os.uname().machine}"
        target = output / name
        archive_target = output / f"SubSpace-{version}-{sys.platform}-{os.uname().machine}.zip"
        logger.info("Embedding the client, theme builder, server manager, server and source in the Qt installer.")
        executable = freeze(ROOT / "SubSpace_Installer.py", name, work / "installer",
                            [(ROOT / "color_scheme", "color_scheme"), (payload, "payload")])
        # Stage both files on the destination filesystem before replacing either one.
        with tempfile.TemporaryDirectory(prefix=".subspace-build-", dir=output) as staging:
            staged_installer = Path(staging) / target.name
            staged_archive = Path(staging) / archive_target.name
            shutil.copyfile(executable, staged_installer)
            staged_installer.chmod(0o700)
            with zipfile.ZipFile(staged_archive, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                archive.write(staged_installer, target.name)
                archive.write(ROOT / "installer" / "README.md", "README.md")
                archive.write(ROOT / "theme_builder" / "README.md", "THEME_BUILDER.md")
                archive.writestr("VERSION.txt", version + "\n")
            staged_archive.chmod(0o600)
            for staged in (staged_installer, staged_archive):
                with staged.open("rb") as artifact:
                    os.fsync(artifact.fileno())
            for staged, destination in ((staged_installer, target), (staged_archive, archive_target)):
                if destination.exists():
                    logger.info("Replacing %s", destination)
                staged.replace(destination)
    logger.info("Installer build completed: %s", target)
    logger.info("Versioned installer distribution completed: %s", archive_target)
    return target


def main():
    parser = argparse.ArgumentParser(description="Build a self-contained native SubSpace installer.")
    parser.add_argument("--server-project", type=Path, required=True, help="SubSpace-Server Gradle project")
    parser.add_argument("--output", type=Path, help="Optional explicit path to the repository's dist directory")
    arguments = parser.parse_args()
    output = ROOT / "dist"
    if arguments.output is not None and arguments.output.expanduser().absolute() != output:
        parser.error(f"Installer output must be {output}; omit --output to use it automatically.")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    build(arguments.server_project, output)


if __name__ == "__main__":
    main()
