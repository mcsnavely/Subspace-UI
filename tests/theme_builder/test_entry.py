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


def test_gui_mode_runs_without_a_terminal_and_logs_failures(workspace, monkeypatch, caplog):
    run = Mock(return_value=0)
    monkeypatch.setattr(entry, "run", run)
    assert entry.main(arguments(workspace)) == 0
    assert run.call_args.args[0].theme_directory == workspace.theme_directory
    run.side_effect = RuntimeError("terminal closed")
    with pytest.raises(RuntimeError):
        entry.main(arguments(workspace))
    assert "Theme builder failed (RuntimeError)." in caplog.text


def test_list_offers_the_system_theme_and_flags_it_when_active(workspace, capsys):
    entry.main(arguments(workspace, "--list"))
    assert dict(line.split("\t", 1) for line in capsys.readouterr().out.splitlines())["system"] == \
        "built-in\t(operating system)"

    workspace.activate("system")
    entry.main(arguments(workspace, "--list"))
    lines = dict(line.split("\t", 1) for line in capsys.readouterr().out.splitlines())
    assert lines["system"].startswith("active,built-in\t")
    assert lines["brown"].startswith("built-in\t")
