# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

"""Hooks the installer uses to hand a new installation over to the menu-bar app."""
import logging
import subprocess
import sys

from installer.core import MANAGER_APP, MANAGER_EXECUTABLE, child_environment
from server_manager.paths import APP_NAME
from server_manager.runtime import INSTALLED, ServerTarget
from server_manager.service import LaunchdService, LoginItem, run_command
from server_manager.settings import ManagerSettings


logger = logging.getLogger(__name__)


def installed_manager(home, platform=sys.platform):
    """The menu-bar app inside an installation: a .app bundle on macOS, otherwise one executable."""
    return home / MANAGER_APP if platform == "darwin" else home / MANAGER_EXECUTABLE


def installed_manager_command(home, platform=sys.platform):
    manager = installed_manager(home, platform)
    return [str(manager / "Contents" / "MacOS" / APP_NAME)] if platform == "darwin" else [str(manager)]


def register_installation(home, start_at_login, runner=run_command, platform=sys.platform, command=None):
    """Add the installation to the menu-bar app; on macOS optionally start it and its server at login.

    Returns an error message when the server could not be started now; the installation itself is unaffected.
    """
    target = ServerTarget(INSTALLED, home)
    ManagerSettings().add(target)
    logger.info("Registered %s with the SubSpace Server menu-bar app.", target.path)
    if platform != "darwin":
        return None
    command = command or installed_manager_command(target.path, platform)
    service = LaunchdService(target, runner, command=command)
    LoginItem(command).set_enabled(start_at_login)
    service.set_start_at_login(start_at_login)
    if not start_at_login:
        return None
    try:
        if not service.service_pid():
            service.start()
    except (OSError, RuntimeError) as error:
        logger.error("Unable to start the installed server: %s", error)
        return f"The server could not be started: {error}"
    return None


def open_manager(home, platform=sys.platform):
    manager = installed_manager(home, platform)
    logger.info("Opening the SubSpace Server menu-bar app at %s.", manager)
    command = ["open", str(manager)] if platform == "darwin" else [str(manager)]
    return subprocess.Popen(command, cwd=home, env=child_environment(), start_new_session=True)
