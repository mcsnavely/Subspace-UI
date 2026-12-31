# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import json
import logging
import subprocess
import sys
from unittest.mock import Mock
import pytest

import SubSpace_Installer as entry
from utils.legal_notice import COPYRIGHT
from utils.version import UI_VERSION


def bundled_programs(themes="brown\tbuilt-in\t/bundle/color_scheme/brown.properties\n",
                     version="SubSpace Server 1.0.0\n"):
    def run(command, **kwargs):
        if command[0] == "ditto":
            return subprocess.CompletedProcess(command, 0, "", "")
        output = version if command[-1] == "--version" else themes
        return Mock(stdout=output, returncode=0)

    return Mock(side_effect=run)


def test_packaged_bundle_verification_does_not_open_ui(payload, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["installer", "--payload", str(payload), "--verify-bundle"])
    run = bundled_programs()
    monkeypatch.setattr(entry.subprocess, "run", run)
    assert entry.main() == 0
    assert json.loads(capsys.readouterr().out)["platform"] == sys.platform
    client, theme_builder, manager = (call.args[0] for call in run.call_args_list if call.args[0][0] != "ditto")
    assert client[0].endswith("SubSpace-client") and client[1] == "--help"
    assert theme_builder[0].endswith("SubSpace-theme-builder") and theme_builder[1] == "--list"
    expected = ("SubSpace Server.app/Contents/MacOS/SubSpace Server" if sys.platform == "darwin"
                else "SubSpace-server-manager")
    assert manager[0].endswith(expected) and manager[1] == "--version"
    assert all(call.kwargs["check"] for call in run.call_args_list if call.args[0][0] != "ditto")


@pytest.mark.parametrize("broken", ["theme builder", "menu-bar app"])
def test_bundle_verification_rejects_programs_that_do_not_start(payload, monkeypatch, broken):
    monkeypatch.setattr(sys, "argv", ["installer", "--payload", str(payload), "--verify-bundle"])
    run = bundled_programs(themes="system\tactive,built-in\t(operating system)\n" if broken == "theme builder"
                           else "brown",
                           version="" if broken == "menu-bar app" else "SubSpace Server 1.0.0")
    monkeypatch.setattr(entry.subprocess, "run", run)
    with pytest.raises(ValueError, match=broken):
        entry.main()


def test_installation_entry_opens_the_themed_wizard(monkeypatch, caplog):
    caplog.set_level(logging.INFO)
    app = Mock()
    app.exec.return_value = 0
    wizard = Mock()
    factory = Mock(return_value=wizard)
    style = Mock()
    monkeypatch.setattr(sys, "argv", ["installer"])
    monkeypatch.setattr(entry.QtWidgets, "QApplication", Mock(return_value=app))
    monkeypatch.setattr(entry, "InstallerWizard", factory)
    monkeypatch.setattr(entry, "apply_color_scheme", style)
    assert entry.main() == 0
    assert factory.call_args.args[0].name == "payload"
    style.assert_called_once_with(app, "system")
    assert f"SubSpace Installer {UI_VERSION}" in caplog.messages and COPYRIGHT in caplog.messages
    wizard.show.assert_called_once()
    app.exec.assert_called_once()


def test_entry_rejects_unsupported_os(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["installer"])
    monkeypatch.setattr(sys, "platform", "unsupported")
    with pytest.raises(SystemExit):
        entry.main()
