# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import os
import plistlib
import sys

import pytest

from server_manager import registration
from server_manager.runtime import INSTALLED, ServerTarget
from server_manager.service import LoginItem
from server_manager.settings import ManagerSettings
from tests.server_manager.test_service import FakeLaunchctl


APP_EXECUTABLE = ("SubSpace Server.app", "Contents", "MacOS", "SubSpace Server")


def test_installed_manager_is_the_app_bundle_on_macos_and_an_executable_elsewhere(tmp_path):
    assert registration.installed_manager(tmp_path, "darwin") == tmp_path / "SubSpace Server.app"
    assert registration.installed_manager_command(tmp_path, "darwin") == [str(tmp_path.joinpath(*APP_EXECUTABLE))]
    assert registration.installed_manager(tmp_path, "linux") == tmp_path / "SubSpace-server-manager"
    assert registration.installed_manager_command(tmp_path, "linux") == [str(tmp_path / "SubSpace-server-manager")]


def test_installation_starts_with_its_own_app_at_login(tmp_path):
    launchctl = FakeLaunchctl()
    assert registration.register_installation(tmp_path, True, launchctl, "darwin") is None
    target = ServerTarget(INSTALLED, tmp_path)
    assert ManagerSettings().targets == [target]
    command = registration.installed_manager_command(target.path, "darwin")
    login_item = LoginItem(command)
    assert login_item.enabled
    with login_item.path.open("rb") as source:
        assert plistlib.load(source)["ProgramArguments"] == command
    server_plists = [path for path in login_item.path.parent.glob("*.plist") if path != login_item.path]
    with server_plists[0].open("rb") as source:
        document = plistlib.load(source)
    assert document["RunAtLoad"] is True
    assert document["ProgramArguments"] == [*command, "--run-server", INSTALLED, str(target.path)]
    assert launchctl.actions() == ["print", "print", "bootout", "bootstrap"]


def test_running_server_is_not_restarted(tmp_path):
    launchctl = FakeLaunchctl(pid=os.getpid())
    assert registration.register_installation(tmp_path, True, launchctl, "darwin") is None
    assert launchctl.actions() == ["print"]


def test_opting_out_registers_without_login_items_or_starting(tmp_path):
    launchctl = FakeLaunchctl()
    LoginItem(["/old"]).set_enabled(True)
    assert registration.register_installation(tmp_path, False, launchctl, "darwin") is None
    assert ManagerSettings().targets == [ServerTarget(INSTALLED, tmp_path)]
    assert not LoginItem().enabled
    assert not list(LoginItem().path.parent.glob("*.plist"))
    assert "bootstrap" not in launchctl.actions()


def test_start_failure_is_reported_without_undoing_registration(tmp_path, caplog):
    launchctl = FakeLaunchctl()
    launchctl.bootstrap_result.returncode = 5
    launchctl.bootstrap_result.stderr = "Bootstrap failed: 5: Input/output error"
    message = registration.register_installation(tmp_path, True, launchctl, "darwin")
    assert message.startswith("The server could not be started:")
    assert "Input/output error" in message
    assert LoginItem().enabled
    assert "Unable to start the installed server" in caplog.text


def test_other_platforms_only_register_the_installation(tmp_path):
    launchctl = FakeLaunchctl()
    assert registration.register_installation(tmp_path, True, launchctl, "linux") is None
    assert ManagerSettings().targets == [ServerTarget(INSTALLED, tmp_path)]
    assert launchctl.calls == []


@pytest.mark.parametrize("platform", ["darwin", "linux"])
def test_open_manager_launches_the_installed_app_detached(tmp_path, monkeypatch, platform):
    launches = []
    monkeypatch.setattr(registration.subprocess, "Popen", lambda command, **kwargs: launches.append(
        (command, kwargs)))
    registration.open_manager(tmp_path, platform)
    command, options = launches[0]
    expected = (["open", str(tmp_path / "SubSpace Server.app")] if platform == "darwin"
                else [str(tmp_path / "SubSpace-server-manager")])
    assert command == expected
    assert options["start_new_session"] is True
    assert options["cwd"] == tmp_path
    assert not any(key.startswith("SPRING_") for key in options["env"])


def test_registration_uses_the_current_platform_by_default(tmp_path):
    launchctl = FakeLaunchctl()
    registration.register_installation(tmp_path, False, launchctl)
    assert ManagerSettings().targets == [ServerTarget(INSTALLED, tmp_path)]
    assert registration.installed_manager(tmp_path) == registration.installed_manager(tmp_path, sys.platform)
