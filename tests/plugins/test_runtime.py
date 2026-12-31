# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import hashlib
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from plugins.runtime import PluginContext, PluginRuntime, PluginTasks


def test_chunked_install_stages_local_code_until_server_confirmation(qtbot, tmp_path, plugin_bundle):
    runtime = PluginRuntime(tmp_path / "plugins")
    data = plugin_bundle.read_bytes()
    received = bytearray()
    client = Mock()

    def request(action, payload=None):
        if action == "BEGIN_INSTALL":
            assert payload["totalSize"] == len(data)
            assert payload["sha256"] == hashlib.sha256(data).hexdigest()
            assert not (runtime.registry.directory / "example.echo").exists()
            return {"transferId": "test", "chunkSize": 1024}
        if action == "WRITE_INSTALL_CHUNK":
            assert payload["offset"] == len(received)
            received.extend(base64.b64decode(payload["content"]))
            return {"offset": len(received)}
        if action == "COMPLETE_INSTALL":
            assert bytes(received) == data
            assert not (runtime.registry.directory / "example.echo").exists()
            return {"restartRequired": True, "plugin": {"key": "example.echo"}}
        pytest.fail(action)

    client.request.side_effect = request
    runtime.client = lambda network: client
    stage = runtime.registry.stage

    def stage_then_change_source(bundle, **kwargs):
        result = stage(bundle, **kwargs)
        plugin_bundle.write_bytes(b"changed source file")
        return result

    runtime.registry.stage = stage_then_change_source
    result = runtime.install(None, plugin_bundle)
    assert result["restartRequired"]
    assert (runtime.registry.directory / "example.echo" / "client" / "echo.py").exists()
    assert not runtime.registry.installed


def test_custom_component_requests_keep_the_mediator_message_envelope():
    import json
    from controller.services.file_transfer_client import FileTransferClient
    network = Mock()
    client = FileTransferClient(network, component="EchoComponent", actions=("ECHO",))
    sent = []

    def send(data):
        message = json.loads(data)
        sent.append(message)
        client.receive(json.dumps({
            "requestId": message["requestId"], "targetAction": "ECHO", "responseCode": "OK",
            "payload": base64.b64encode(b'{"text":"hello"}').decode(),
        }))

    network.send_bytes.side_effect = send
    assert client.request("ECHO", {"text": "hello"}) == {"text": "hello"}
    assert sent[0]["targetKey"] == "EchoComponent"
    assert json.loads(base64.b64decode(sent[0]["payload"])) == {"text": "hello"}


def test_failed_server_install_keeps_no_local_module_and_cancels(qtbot, tmp_path, plugin_bundle):
    runtime = PluginRuntime(tmp_path / "plugins")
    client = Mock()
    client.request.side_effect = [{"transferId": "test", "chunkSize": 1024},
                                  ValueError("server rejected chunk"), {}]
    runtime.client = lambda network: client
    with pytest.raises(ValueError, match="server rejected"):
        runtime.install(None, plugin_bundle)
    assert not list(runtime.registry.directory.iterdir())
    assert client.request.call_args.args == ("CANCEL_INSTALL", {"transferId": "test"})


def test_server_rejecting_uninstall_retains_local_data(qtbot, tmp_path, plugin_bundle):
    runtime = PluginRuntime(tmp_path / "plugins")
    runtime.install_client(plugin_bundle)
    client = Mock()
    client.request.side_effect = ValueError("not authorized")
    runtime.client = lambda network: client
    with pytest.raises(ValueError, match="not authorized"):
        runtime.uninstall(None, "example.echo")
    assert (runtime.registry.directory / "example.echo").exists()


def test_failed_install_cancellation_preserves_original_error(qtbot, tmp_path, plugin_bundle, caplog):
    runtime = PluginRuntime(tmp_path / "plugins")
    client = Mock()
    client.request.side_effect = [
        {"transferId": "test", "chunkSize": 1024},
        ValueError("server rejected chunk"),
        ValueError("Install transfer not found or expired"),
    ]
    runtime.client = lambda network: client
    with pytest.raises(ValueError, match="server rejected chunk") as failure:
        runtime.install(None, plugin_bundle)
    assert "Install transfer not found or expired" in failure.value.__notes__[0]
    assert "Plugin install cancellation failed" in caplog.text
    assert not list(runtime.registry.directory.iterdir())


def test_context_rejects_undeclared_actions_and_emits_worker_results(qtbot, tmp_path, plugin_bundle, plugin_manifest):
    runtime = PluginRuntime(tmp_path / "plugins")
    runtime.install_client(plugin_bundle)
    session = SimpleNamespace(id="session", address="localhost", port=1776, network=Mock())
    context = PluginContext(session, plugin_manifest, runtime.registry, None)
    context.client = Mock()
    context.client.request.return_value = {"text": "echo"}
    results, errors = [], []
    context.response.connect(lambda action, result: results.append((action, result)))
    context.error.connect(lambda action, error: errors.append((action, error)))
    context.request("NOT_DECLARED")
    assert errors[0][0] == "NOT_DECLARED"
    context.request("ECHO", {"text": "echo"})
    qtbot.waitUntil(lambda: bool(results))
    qtbot.waitUntil(lambda: not context.workers)
    assert results == [("ECHO", {"text": "echo"})]
    assert context.data_path.is_dir()


def test_plugin_exception_is_reported_not_raised_from_qt(qtbot):
    tasks = PluginTasks()
    errors = []

    def broken():
        raise RuntimeError("plugin failure")

    tasks.submit(broken, lambda value: pytest.fail("must not succeed"), errors.append)
    qtbot.waitUntil(lambda: bool(errors))
    qtbot.waitUntil(lambda: not tasks.workers)
    assert "plugin failure" in errors[0]
