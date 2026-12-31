# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import os
import plistlib
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from server_manager import service as service_module
from server_manager.runtime import state_directory
from server_manager.service import (
    LaunchdService,
    LoginItem,
    ProcessService,
    ServerState,
    ServerStatus,
    evaluate_status,
    port_listeners,
    process_alive,
    read_pid,
    service_for,
)
from server_manager.supervisor import EXIT_STATUS_FILE, SUPERVISOR_PID_FILE


def result(returncode=0, stdout="", stderr=""):
    return SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)


class FakeLaunchctl:
    """Records launchctl calls and answers `print` like launchd for a loaded or unloaded job."""

    def __init__(self, pid=None, listeners=""):
        self.pid = pid
        self.listeners = listeners
        self.calls = []
        self.bootstrap_result = result()

    def __call__(self, command, timeout=15):
        self.calls.append(command)
        if command[0] == "lsof":
            return result(0 if self.listeners else 1, self.listeners)
        action = command[1]
        if action == "print":
            if self.pid is None:
                return result(113, stderr="Could not find service")
            return result(stdout="\tstate = running\n" + (f"\tpid = {self.pid}\n" if self.pid else "")
                          + "\t\tpid = 1\n")
        if action == "bootstrap":
            if self.bootstrap_result.returncode == 0:
                self.pid = os.getpid()
            return self.bootstrap_result
        if action == "bootout":
            loaded = self.pid is not None
            self.pid = None
            return result() if loaded else result(3, stderr="Boot-out failed: 3: No such process")
        raise AssertionError(command)

    def actions(self):
        return [call[1] for call in self.calls if call[0] == "launchctl"]


@pytest.fixture
def launchctl():
    return FakeLaunchctl()


@pytest.fixture
def launchd(target, launchctl):
    return LaunchdService(target, launchctl, uid=501)


def test_launchd_plist_runs_the_supervisor_in_the_login_session(launchd, target, launchctl, tmp_path):
    launchd.start()
    assert launchctl.actions() == ["print", "bootout", "bootstrap"]
    assert launchctl.calls[-1] == ["launchctl", "bootstrap", "gui/501", str(launchd.session_plist)]
    with launchd.session_plist.open("rb") as handle:
        document = plistlib.load(handle)
    assert document["Label"] == f"app.mikoshi.subspace.server.{target.key}"
    assert document["ProgramArguments"][-3:] == ["--run-server", "installed", str(target.path)]
    assert document["RunAtLoad"] is True and "KeepAlive" not in document
    assert document["LimitLoadToSessionType"] == "Aqua"
    assert document["StandardOutPath"] == str(state_directory(target) / "supervisor.log")
    assert "/usr/bin" in document["EnvironmentVariables"]["PATH"]
    assert document["EnvironmentVariables"]["SUBSPACE_SERVER_MANAGER_HOME"] == os.environ[
        "SUBSPACE_SERVER_MANAGER_HOME"]
    assert not launchd.starts_at_login and not launchd.login_plist.exists()


def test_launchd_start_refuses_running_jobs_and_reports_bootstrap_errors(launchd, launchctl):
    launchctl.pid = 99
    with pytest.raises(RuntimeError, match="already running"):
        launchd.start()
    launchctl.pid = None
    launchctl.bootstrap_result = result(5, stderr="Input/output error")
    with pytest.raises(RuntimeError, match="Input/output error"):
        launchd.start()


def test_start_at_login_moves_the_job_into_launch_agents(launchd, launchctl, monkeypatch):
    monkeypatch.setenv("JAVA_HOME", "/opt/jdk")
    launchd.set_start_at_login(True)
    assert launchd.starts_at_login
    with launchd.login_plist.open("rb") as handle:
        assert plistlib.load(handle)["EnvironmentVariables"]["JAVA_HOME"] == "/opt/jdk"
    launchd.start()
    assert launchctl.calls[-1][-1] == str(launchd.login_plist)
    launchd.set_start_at_login(False)
    assert not launchd.login_plist.exists() and launchd.session_plist.exists()
    launchctl.pid = None
    launchd.session_plist.unlink()
    launchd.set_start_at_login(False)
    assert not launchd.session_plist.exists()


def test_stop_boots_out_and_waits_for_the_supervisor(launchd, launchctl, monkeypatch):
    launchd.stop()
    assert launchctl.actions() == ["print"]
    launchctl.pid = 4242
    alive = iter([True, False])
    monkeypatch.setattr(service_module, "process_alive", lambda pid: next(alive, False))
    monkeypatch.setattr(service_module.time, "sleep", lambda _seconds: None)
    launchd.stop()
    assert launchctl.actions()[-1] == "bootout" and launchctl.pid is None


def test_stop_times_out_when_the_supervisor_survives(launchd, launchctl, monkeypatch):
    launchctl.pid = 4242
    monkeypatch.setattr(service_module, "process_alive", lambda pid: True)
    with pytest.raises(RuntimeError, match="did not stop in time"):
        launchd.stop(timeout=0)


def test_restart_and_forget_remove_every_launchd_file(launchd, launchctl, monkeypatch, caplog):
    monkeypatch.setattr(service_module, "process_alive", lambda pid: False)
    launchd.start()
    launchd.restart()
    assert launchctl.actions()[-3:] == ["print", "bootout", "bootstrap"]
    launchd.set_start_at_login(True)
    launchd.forget()
    assert not launchd.login_plist.exists() and not launchd.session_plist.exists()
    launchctl.calls.clear()
    launchd._launchctl = Mock(return_value=result(1, stderr="denied"))
    launchd._bootout()
    assert "returned 1: denied" in caplog.text


def test_service_pid_distinguishes_loaded_idle_and_running_jobs(launchd, launchctl):
    assert launchd.service_pid() is None
    launchctl.pid = 0
    assert launchd.service_pid() == 0
    launchctl.pid = 77
    assert launchd.service_pid() == 77


def test_status_requires_the_server_process_to_own_the_port(runtime, port, monkeypatch):
    runtime.pid_path.write_text(str(os.getpid()))
    runner = FakeLaunchctl(listeners=f"{os.getpid()}\n")
    assert evaluate_status(runtime, 10, runner) == ServerStatus(
        ServerState.RUNNING, port, os.getpid(), f"Listening on port {port}")
    runner.listeners = "1\n"
    assert evaluate_status(runtime, 10, runner).state == ServerState.STARTING
    runtime.pid_path.unlink()
    assert evaluate_status(runtime, 10, runner).detail == "Launching Java"
    other = evaluate_status(runtime, None, runner)
    assert other.state == ServerState.EXTERNAL and "used by another program (PID 1)" in other.detail
    runner.listeners = ""
    assert evaluate_status(runtime, None, runner).state == ServerState.STOPPED
    (state_directory(runtime.target) / EXIT_STATUS_FILE).write_text("1")
    assert evaluate_status(runtime, 0, runner).state == ServerState.FAILED
    runtime.properties_path.write_text("server.port=0\n")
    assert evaluate_status(runtime, None, runner).state == ServerState.FAILED


def test_status_without_lsof_trusts_the_live_server_pid(runtime, port):
    runtime.pid_path.write_text(str(os.getpid()))
    assert evaluate_status(runtime, 10, Mock(side_effect=OSError)).state == ServerState.RUNNING
    assert port_listeners(port, Mock(return_value=result(2))) is None
    assert ServerStatus(ServerState.STOPPING).active and not ServerStatus(ServerState.EXTERNAL).active


def test_launchd_status_combines_the_job_and_runtime(launchd, launchctl, runtime, port):
    assert launchd.status(runtime).state == ServerState.STOPPED


def test_pid_helpers_handle_missing_invalid_and_foreign_processes(tmp_path, monkeypatch):
    assert read_pid(tmp_path / "missing") is None
    (tmp_path / "pid").write_text("abc")
    assert read_pid(tmp_path / "pid") is None
    (tmp_path / "pid").write_text("-4")
    assert read_pid(tmp_path / "pid") is None
    assert process_alive(os.getpid()) and not process_alive(None)
    monkeypatch.setattr(service_module.os, "kill", Mock(side_effect=PermissionError))
    assert process_alive(1)
    monkeypatch.setattr(service_module.os, "kill", Mock(side_effect=ProcessLookupError))
    assert not process_alive(12345)


def test_process_service_runs_a_detached_supervisor(target, runtime, port, monkeypatch):
    popen = Mock()
    monkeypatch.setattr(service_module.subprocess, "Popen", popen)
    process = ProcessService(target, FakeLaunchctl())
    process.start()
    assert popen.call_args.args[0][-3:] == ["--run-server", "installed", str(target.path)]
    assert popen.call_args.kwargs["start_new_session"]
    assert process.status(runtime).state == ServerState.STOPPED
    (state_directory(target) / SUPERVISOR_PID_FILE).write_text(str(os.getpid()))
    with pytest.raises(RuntimeError, match="already running"):
        process.start()
    with pytest.raises(RuntimeError, match="only supported on macOS"):
        process.set_start_at_login(True)
    process.set_start_at_login(False)


def test_process_service_stops_and_restarts_the_supervisor(target, monkeypatch):
    sleeper = subprocess.Popen(["sleep", "30"])
    process = ProcessService(target)
    process.pid_path.write_text(str(sleeper.pid))
    monkeypatch.setattr(service_module, "process_alive", lambda pid: sleeper.poll() is None)
    popen = Mock()
    monkeypatch.setattr(service_module.subprocess, "Popen", popen)
    process.restart()
    assert sleeper.wait(timeout=5) == -service_module.signal.SIGTERM
    assert popen.call_count == 1
    process.forget()


def test_process_service_reports_a_supervisor_that_will_not_stop(target, monkeypatch):
    process = ProcessService(target)
    process.pid_path.write_text(str(os.getpid()))
    monkeypatch.setattr(service_module.os, "kill", Mock())
    with pytest.raises(RuntimeError, match="did not stop in time"):
        process.stop(timeout=0)


def test_platform_selects_launchd_on_macos(target):
    assert isinstance(service_for(target, platform="darwin"), LaunchdService)
    assert isinstance(service_for(target, platform="linux"), ProcessService)


def test_login_item_opens_the_menu_bar_app(tmp_path):
    item = LoginItem()
    assert not item.enabled
    item.set_enabled(True)
    with item.path.open("rb") as handle:
        document = plistlib.load(handle)
    assert document["Label"] == "app.mikoshi.subspace.server-manager"
    assert document["ProcessType"] == "Interactive" and document["RunAtLoad"] is True
    assert document["ProgramArguments"][-1].endswith("SubSpace_Server_Manager.py")
    item.set_enabled(False)
    assert not item.enabled
