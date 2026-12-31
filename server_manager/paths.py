# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import os
from pathlib import Path
import sys


APP_NAME = "SubSpace Server"
MANAGER_ENTRY = "SubSpace_Server_Manager.py"
MANAGER_HOME_VARIABLE = "SUBSPACE_SERVER_MANAGER_HOME"
LAUNCH_AGENTS_VARIABLE = "SUBSPACE_LAUNCH_AGENTS_DIR"
ROOT = Path(__file__).resolve().parent.parent


def manager_home():
    """Folder holding the manager's settings and per-server runtime state."""
    configured = os.environ.get(MANAGER_HOME_VARIABLE)
    if configured:
        return Path(configured).expanduser().absolute()
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_NAME
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "subspace-server"


def launch_agents_dir():
    configured = os.environ.get(LAUNCH_AGENTS_VARIABLE)
    return Path(configured).expanduser().absolute() if configured else Path.home() / "Library" / "LaunchAgents"


def manager_command():
    """Command that starts this manager, frozen or from source, without arguments."""
    if getattr(sys, "frozen", False):
        return [sys.executable]
    return [sys.executable, str(ROOT / MANAGER_ENTRY)]


def application_bundle():
    """The enclosing macOS .app bundle when running frozen from one, otherwise None."""
    if not getattr(sys, "frozen", False):
        return None
    for parent in Path(sys.executable).resolve().parents:
        if parent.suffix == ".app":
            return parent
    return None
