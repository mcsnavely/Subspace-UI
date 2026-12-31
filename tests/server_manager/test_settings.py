# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import json
from unittest.mock import Mock

from server_manager import settings as settings_module
from server_manager.runtime import DEVELOPMENT, INSTALLED, ServerTarget
from server_manager.settings import ManagerSettings, discover_default_targets


def test_settings_persist_targets_selection_and_keep_awake_privately(tmp_path, manager_home):
    first = ServerTarget(INSTALLED, tmp_path / "one")
    second = ServerTarget(DEVELOPMENT, tmp_path / "two")
    settings = ManagerSettings()
    assert settings.selected is None
    settings.add(first)
    settings.add(second, select=False)
    settings.add(first)
    settings.set_keep_awake(second, False)
    path = manager_home / "settings.json"
    assert path.stat().st_mode & 0o777 == 0o600
    reloaded = ManagerSettings()
    assert reloaded.targets == [first, second]
    assert reloaded.selected == first
    assert reloaded.keep_awake(first) is True and reloaded.keep_awake(second) is False
    reloaded.select(second)
    assert ManagerSettings().selected == second


def test_removing_the_selected_target_selects_the_next_one(tmp_path):
    first = ServerTarget(INSTALLED, tmp_path / "one")
    second = ServerTarget(INSTALLED, tmp_path / "two")
    settings = ManagerSettings()
    settings.add(first)
    settings.add(second)
    settings.remove(second)
    assert settings.selected == first
    settings.remove(first)
    settings.remove(first)
    assert settings.targets == [] and settings.selected is None
    assert settings.keep_awake(first) is True


def test_unreadable_and_invalid_settings_are_ignored(manager_home, caplog):
    manager_home.mkdir(parents=True)
    path = manager_home / "settings.json"
    path.write_text("{")
    assert ManagerSettings().targets == []
    path.write_text(json.dumps({"servers": [{"kind": "container", "path": "/x"}, {"path": "/y"},
                                            {"kind": "installed", "path": "/z", "keep_awake": False},
                                            {"kind": "installed", "path": "/z"}], "selected": "missing"}))
    settings = ManagerSettings()
    assert [target.path.name for target in settings.targets] == ["z"]
    assert settings.selected == settings.targets[0]
    assert settings.keep_awake(settings.targets[0]) is False
    assert "Ignoring" in caplog.text


def test_default_target_is_the_enclosing_installation_or_home_subspace(tmp_path, monkeypatch):
    home = tmp_path / "SubSpace"
    home.mkdir()
    settings = ManagerSettings()
    discover_default_targets(settings, home)
    assert settings.targets == []
    (home / "installation.json").write_text("{}")
    discover_default_targets(settings, home)
    assert settings.targets == [ServerTarget(INSTALLED, home)]
    bundled = tmp_path / "Bundled"
    bundled.mkdir()
    (bundled / "installation.json").write_text("{}")
    monkeypatch.setattr(settings_module, "application_bundle", Mock(return_value=bundled / "SubSpace Server.app"))
    fresh = ManagerSettings(tmp_path / "other.json")
    discover_default_targets(fresh, home)
    assert fresh.targets == [ServerTarget(INSTALLED, bundled)]
    discover_default_targets(fresh, home)
    assert len(fresh.targets) == 1
