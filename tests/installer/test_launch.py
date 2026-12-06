from io import BytesIO
import json
from unittest.mock import Mock

import pytest

from installer import launch


@pytest.fixture
def installed(tmp_path):
    settings = {"java": "/usr/bin/java", "port": 1776,
                "spring": {"spring.datasource.url": f"jdbc:sqlite:{tmp_path / 'subspace_db.sqlite'}"}}
    (tmp_path / "installation.json").write_text(json.dumps(settings))
    return tmp_path


def test_server_launch_uses_saved_java_configuration_and_checks_readiness(installed, monkeypatch):
    process = Mock(pid=4321)
    process.stdout = BytesIO()
    process.poll.return_value = None
    popen = Mock(return_value=process)
    monkeypatch.setattr(launch.subprocess, "Popen", popen)
    probe = Mock()
    monkeypatch.setattr(launch.socket, "socket", lambda: Mock(
        __enter__=Mock(return_value=probe), __exit__=Mock(return_value=False)))
    connection = Mock()
    monkeypatch.setattr(launch.socket, "create_connection", lambda *args, **kwargs: Mock(
        __enter__=Mock(return_value=connection), __exit__=Mock(return_value=False)))
    progress = []
    assert launch.start_server(installed, lambda *args: progress.append(args)) is process
    args, kwargs = popen.call_args
    assert args[0] == ["/usr/bin/java", "-jar", str(installed / "server.jar")]
    assert kwargs["cwd"] == installed
    assert kwargs["env"]["SUBSPACE_HOME"] == str(installed)
    assert json.loads(kwargs["env"]["SPRING_APPLICATION_JSON"])["spring.datasource.url"].endswith(
        "subspace_db.sqlite")
    assert kwargs["start_new_session"]
    assert kwargs["stdout"] == launch.subprocess.PIPE
    assert progress == [(0, "Waiting for the server to listen"), (100, "Server ready")]
    assert (installed / "server.log").stat().st_mode & 0o777 == 0o600
    process.terminate.assert_not_called()


def test_server_log_capture_truncates_to_configured_size(installed):
    log_path = installed / "server.log"
    log_path.write_bytes(b"0123456789")
    process = Mock(stdout=BytesIO(b"abcdefghij"))

    capture = launch._capture_process_log(process, log_path, 10)
    capture.join(timeout=1)

    assert not capture.is_alive()
    assert log_path.read_bytes() == b"cdefghij"


def test_server_port_in_use_is_not_mistaken_for_a_successful_launch(installed, monkeypatch):
    probe = Mock()
    probe.bind.side_effect = OSError("in use")
    monkeypatch.setattr(launch.socket, "socket", lambda: Mock(
        __enter__=Mock(return_value=probe), __exit__=Mock(return_value=False)))
    popen = Mock()
    monkeypatch.setattr(launch.subprocess, "Popen", popen)
    with pytest.raises(RuntimeError, match="already in use"):
        launch.start_server(installed, lambda *args: None)
    popen.assert_not_called()


@pytest.mark.parametrize("failure", ["exit", "timeout", "connection_error"])
def test_failed_server_start_surfaces_error_and_stops_only_launched_process(installed, monkeypatch, failure):
    process = Mock()
    process.stdout = BytesIO()
    process.poll.return_value = 1 if failure == "exit" else None
    process.returncode = 1
    monkeypatch.setattr(launch.subprocess, "Popen", Mock(return_value=process))
    probe = Mock()
    monkeypatch.setattr(launch.socket, "socket", lambda: Mock(
        __enter__=Mock(return_value=probe), __exit__=Mock(return_value=False)))
    if failure == "connection_error":
        monkeypatch.setattr(launch.socket, "create_connection", Mock(side_effect=OSError("unexpected error")))
    elif failure == "timeout":
        process.wait.side_effect = [launch.subprocess.TimeoutExpired("java", 10), None]
    with pytest.raises((RuntimeError, TimeoutError, OSError)):
        launch.start_server(installed, lambda *args: None,
                            timeout=1 if failure in ("connection_error", "exit") else 0)
    if failure == "exit":
        process.terminate.assert_not_called()
    else:
        process.terminate.assert_called_once()
    if failure == "timeout":
        process.kill.assert_called_once()


def test_client_launch_uses_installed_binary_without_inherited_frozen_runtime(installed, monkeypatch):
    popen = Mock()
    monkeypatch.setattr(launch.subprocess, "Popen", popen)
    launch.start_client(installed)
    assert popen.call_args.args[0] == [str(installed / "SubSpace-client")]
    assert popen.call_args.kwargs["env"]["PYINSTALLER_RESET_ENVIRONMENT"] == "1"
    assert popen.call_args.kwargs["start_new_session"]


def test_relative_installation_directory_is_resolved_before_changing_cwd(installed, monkeypatch):
    monkeypatch.chdir(installed.parent)
    popen = Mock()
    monkeypatch.setattr(launch.subprocess, "Popen", popen)
    launch.start_client(installed.name)
    assert popen.call_args.args[0] == [str(installed / "SubSpace-client")]
    assert popen.call_args.kwargs["cwd"] == installed


def test_server_environment_forces_bean_definition_overriding(installed, caplog):
    (installed / "server.properties").write_text("spring.main.allow-bean-definition-overriding=false\n")
    installation = json.loads((installed / "installation.json").read_text())
    environment = launch.server_environment(installed, installation)
    spring = json.loads(environment["SPRING_APPLICATION_JSON"])
    assert spring["spring.main.allow-bean-definition-overriding"] == "true"
    assert "required value" in caplog.text
