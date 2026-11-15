import sys
from unittest.mock import Mock

import pytest

import SubSpace_Theme_Builder as entry


def arguments(workspace, *extra):
    return ["--config", str(workspace.config_path), "--theme-dir", str(workspace.theme_directory),
            "--log-file", str(workspace.config_path.parent / "builder.log"), *extra]


def test_list_prints_names_flags_and_paths(workspace, capsys):
    assert entry.main(arguments(workspace, "--list")) == 0
    lines = dict(line.split("\t", 1) for line in capsys.readouterr().out.splitlines())
    assert lines["brown"].startswith("active,built-in\t")
    assert lines["mine"] == "installed\t{}".format(workspace.theme_directory / "mine.properties")


def test_interactive_mode_requires_a_terminal(workspace, monkeypatch):
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False, raising=False)
    with pytest.raises(SystemExit) as raised:
        entry.main(arguments(workspace))
    assert raised.value.code == 2


def test_interactive_mode_runs_and_logs_failures(workspace, monkeypatch, caplog):
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True, raising=False)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True, raising=False)
    run = Mock(return_value=0)
    monkeypatch.setattr(entry, "run", run)
    assert entry.main(arguments(workspace)) == 0
    assert run.call_args.args[0].theme_directory == workspace.theme_directory
    run.side_effect = RuntimeError("terminal closed")
    with pytest.raises(RuntimeError):
        entry.main(arguments(workspace))
    assert "Theme builder failed." in caplog.text
