import json
import sys
from unittest.mock import Mock
import pytest

import SubSpace_Installer as entry


def test_packaged_bundle_verification_does_not_open_ui(payload, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["installer", "--payload", str(payload), "--verify-bundle"])
    run = Mock()
    monkeypatch.setattr(entry.subprocess, "run", run)
    assert entry.main() == 0
    assert json.loads(capsys.readouterr().out)["platform"] == sys.platform
    assert run.call_args.args[0][1] == "--help"
    assert run.call_args.kwargs["check"]


def test_installation_entry_opens_the_themed_wizard(monkeypatch):
    app = Mock()
    app.exec_.return_value = 0
    wizard = Mock()
    factory = Mock(return_value=wizard)
    style = Mock()
    monkeypatch.setattr(sys, "argv", ["installer"])
    monkeypatch.setattr(entry.QtWidgets, "QApplication", Mock(return_value=app))
    monkeypatch.setattr(entry, "InstallerWizard", factory)
    monkeypatch.setattr(entry, "apply_color_scheme", style)
    assert entry.main() == 0
    assert factory.call_args.args[0].name == "payload"
    style.assert_called_once_with(app, "brown")
    wizard.show.assert_called_once()
    app.exec_.assert_called_once()


def test_entry_rejects_unsupported_os(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["installer"])
    monkeypatch.setattr(sys, "platform", "unsupported")
    with pytest.raises(SystemExit):
        entry.main()
