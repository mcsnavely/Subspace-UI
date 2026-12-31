# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import argparse
import logging
from pathlib import Path
import sys
import json
import subprocess
import tempfile

from PyQt6 import QtWidgets

from installer.wizard import InstallerWizard
from installer.core import child_environment, extract_executable, extract_server_manager, verify_payload
from server_manager.registration import installed_manager_command
from config import SYSTEM_COLOR_SCHEME
from utils.color_scheme import apply_color_scheme
from utils.legal_notice import log_startup_notice
from utils.version import UI_VERSION


def main():
    parser = argparse.ArgumentParser(description="Install a new SubSpace server and desktop client.")
    parser.add_argument("--payload", type=Path, help="Development payload directory (bundled when frozen).")
    parser.add_argument("--verify-bundle", action="store_true",
                        help="Verify embedded checksums and frozen client, theme builder and menu-bar app "
                             "startup without installing.")
    arguments = parser.parse_args()
    if sys.platform not in ("darwin", "linux"):
        parser.error("This installer supports macOS and Linux.")
    payload = arguments.payload or Path(__file__).resolve().parent / "payload"
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    log_startup_notice(logging.getLogger("installer"), "SubSpace Installer", UI_VERSION)
    if arguments.verify_bundle:
        manifest = verify_payload(payload)
        with tempfile.TemporaryDirectory(prefix="subspace-verify-") as temporary:
            client = Path(temporary) / "SubSpace-client"
            extract_executable(payload / "client.zip", client)
            subprocess.run([str(client), "--help"], check=True,
                           capture_output=True, env=child_environment(), timeout=60)
            theme_builder = Path(temporary) / "SubSpace-theme-builder"
            extract_executable(payload / "theme-builder.zip", theme_builder)
            # --list proves the frozen builder starts and can read its bundled themes.
            listing = subprocess.run([str(theme_builder), "--list", "--log-file", str(Path(temporary) / "log")],
                                     check=True, capture_output=True, text=True,
                                     env=child_environment(), timeout=60)
            themes = [line.split("\t")[0] for line in listing.stdout.splitlines() if line.strip()]
            if not set(themes) - {SYSTEM_COLOR_SCHEME}:
                raise ValueError("The embedded theme builder did not list any bundled themes.")
            extract_server_manager(payload / "server-manager.zip", Path(temporary))
            version = subprocess.run([*installed_manager_command(Path(temporary)), "--version"],
                                     check=True, capture_output=True, text=True,
                                     env=child_environment(), timeout=60)
            if not version.stdout.startswith("SubSpace Server "):
                raise ValueError("The embedded SubSpace Server menu-bar app did not report its version.")
        print(json.dumps(manifest, indent=2))
        return 0
    app = QtWidgets.QApplication(sys.argv)
    apply_color_scheme(app, SYSTEM_COLOR_SCHEME)
    wizard = InstallerWizard(payload)
    wizard.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
