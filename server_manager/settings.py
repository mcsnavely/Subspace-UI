# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import json
import logging
from pathlib import Path

from server_manager.paths import application_bundle, manager_home
from server_manager.runtime import INSTALLED, ServerTarget


logger = logging.getLogger(__name__)
SETTINGS_FILE = "settings.json"


class ManagerSettings:
    """Known servers, the selected one and per-server preferences, shared with the supervisor process."""

    def __init__(self, path=None):
        self.path = Path(path) if path else manager_home() / SETTINGS_FILE
        self._targets = []
        self._preferences = {}
        self._selected = None
        self.load()

    def load(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            data = {}
        except (OSError, ValueError) as error:
            logger.warning("Ignoring unreadable server manager settings %s: %s", self.path, error)
            data = {}
        self._targets = []
        self._preferences = {}
        for entry in data.get("servers", []):
            try:
                target = ServerTarget.from_json(entry)
            except (KeyError, TypeError, ValueError):
                logger.warning("Ignoring invalid server entry in %s.", self.path)
                continue
            if target not in self._targets:
                self._targets.append(target)
                self._preferences[target.key] = {"keep_awake": entry.get("keep_awake", True) is not False}
        self._selected = data.get("selected")
        return self

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        data = {
            "servers": [dict(target.to_json(), **self._preferences[target.key]) for target in self._targets],
            "selected": self._selected,
        }
        temporary = self.path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(data, indent=2), encoding="utf-8")
        temporary.chmod(0o600)
        temporary.replace(self.path)

    @property
    def targets(self):
        return list(self._targets)

    @property
    def selected(self):
        return next((target for target in self._targets if target.key == self._selected),
                    self._targets[0] if self._targets else None)

    def add(self, target, select=True):
        if target not in self._targets:
            self._targets.append(target)
            self._preferences[target.key] = {"keep_awake": True}
            logger.info("Added %s server %s.", target.kind, target.path)
        if select:
            self._selected = target.key
        self.save()

    def remove(self, target):
        if target in self._targets:
            self._targets.remove(target)
            self._preferences.pop(target.key, None)
            logger.info("Removed %s server %s from the manager.", target.kind, target.path)
        if self._selected == target.key:
            self._selected = self._targets[0].key if self._targets else None
        self.save()

    def select(self, target):
        self._selected = target.key
        self.save()

    def keep_awake(self, target):
        return self._preferences.get(target.key, {}).get("keep_awake", True)

    def set_keep_awake(self, target, enabled):
        self._preferences.setdefault(target.key, {})["keep_awake"] = bool(enabled)
        self.save()


def discover_default_targets(settings, home=None):
    """Add the installation containing this app, or ~/SubSpace, when no server is configured yet."""
    if settings.targets:
        return
    bundle = application_bundle()
    candidates = [bundle.parent] if bundle else []
    candidates.append(Path(home) if home else Path.home() / "SubSpace")
    for candidate in candidates:
        if (candidate / "installation.json").is_file():
            settings.add(ServerTarget(INSTALLED, candidate))
            return
