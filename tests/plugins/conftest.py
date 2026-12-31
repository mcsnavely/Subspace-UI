# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import json
import zipfile

import pytest


WIDGET = '''from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel
class EchoWidget(QWidget):
    API_VERSION = 1
    CAPABILITIES = frozenset({"text-display"})
    def __init__(self, context, parent=None):
        super().__init__(parent)
        self.context = context
        layout = QVBoxLayout(self)
        self.label = QLabel("Example plugin", self)
        layout.addWidget(self.label)
'''


@pytest.fixture
def plugin_manifest():
    return {
        "schemaVersion": 1, "key": "example.echo", "name": "Echo", "version": "1.0.0",
        "description": "Example", "server": {
            "provider": "example.EchoProvider", "component": "EchoComponent", "apiVersion": 1},
        "ui": {"component": "echo:EchoWidget", "apiVersion": 1, "controls": ["text-display"]},
        "actions": {"ECHO": "connectRemotely"},
    }


@pytest.fixture
def plugin_bundle(tmp_path, plugin_manifest):
    path = tmp_path / "echo.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("plugin.json", json.dumps(plugin_manifest))
        archive.writestr("server/plugin.jar", b"test jar fixture")
        archive.writestr("client/echo.py", WIDGET)
    return path
