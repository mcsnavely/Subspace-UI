# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import argparse

import pytest
from PyQt6.QtWidgets import QApplication


def _shard_option(value):
    try:
        index, count = (int(part) for part in value.split("/"))
        if count < 1 or not 1 <= index <= count:
            raise ValueError
    except ValueError as error:
        raise argparse.ArgumentTypeError("shard must be INDEX/COUNT, with 1 <= INDEX <= COUNT") from error
    return index, count


def pytest_addoption(parser):
    group = parser.getgroup("live SubSpace")
    group.addoption("--live", action="store_true", help="Run isolated real-server / Qt-client tests")
    group.addoption("--live-server-project", help="Path to the SubSpace-Server Gradle project")
    group.addoption("--live-server-jar", help="Use a specific executable server jar")
    group.addoption("--live-build", action="store_true", help="Build the backend bootJar first")
    group.addoption("--live-visible", action="store_true", help="Show the automated Qt windows")
    group.addoption("--live-no-encryption", action="store_true", help="Test unencrypted transport")
    parser.addoption("--ci-shard", type=_shard_option, metavar="INDEX/COUNT",
                     help="Run one deterministic, 1-based shard of the collected tests")


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(config, items):
    shard = config.getoption("--ci-shard")
    if shard is None:
        return
    index, count = shard
    selected_ids = {item.nodeid for position, item in enumerate(sorted(items, key=lambda item: item.nodeid))
                    if position % count == index - 1}
    deselected = [item for item in items if item.nodeid not in selected_ids]
    items[:] = [item for item in items if item.nodeid in selected_ids]
    config.hook.pytest_deselected(items=deselected)


@pytest.fixture(autouse=True)
def manager_home(tmp_path, monkeypatch):
    """Keep every test's menu-bar settings, server state and launchd plists out of the user's Library."""
    home = tmp_path / "manager-home"
    monkeypatch.setenv("SUBSPACE_SERVER_MANAGER_HOME", str(home))
    monkeypatch.setenv("SUBSPACE_LAUNCH_AGENTS_DIR", str(tmp_path / "LaunchAgents"))
    return home


@pytest.fixture(autouse=True)
def isolate_button_visibility_filter():
    """ApplicationContext installs an app-wide filter; keep it from hiding buttons in later tests."""
    app = QApplication.instance()
    already_installed = app is not None and hasattr(app, "_enabled_button_visibility")
    yield
    app = QApplication.instance()
    if app is None or already_installed:
        return
    visibility = getattr(app, "_enabled_button_visibility", None)
    if visibility is not None:
        app.removeEventFilter(visibility)
        del app._enabled_button_visibility
