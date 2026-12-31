# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json
import select
import struct
import pytest
from unittest import mock

from controller.services.messaging.Protocol import Phase, Protocol


@pytest.mark.parametrize("password", ["plain text password", 'quotes" slash\\ newline\n', "caf\u00e9"])
def test_logon_sends_original_plain_text_password(password):
    protocol = Protocol(use_encryption=False)
    protocol.send_all = mock.Mock()
    sock = mock.Mock()

    protocol.login_to_subspace(sock, "7", "Test User", password, "logon-test")

    message = json.loads(protocol.send_all.call_args.args[1])
    payload = json.loads(base64.b64decode(message["payload"]))
    assert message["targetAction"] == "LOGON"
    assert payload == {"username": "Test User", "userId": "7", "password": password}


def test_reset_client_connection_clears_previous_handshake_state():
    protocol = Protocol(use_encryption=False)
    protocol._opts.phase = Phase.SHARED_SECRET
    protocol._opts.remote_public_key = object()
    protocol._opts.shared_secret = "previous-secret"
    protocol.reset_client_connection()
    assert protocol._opts.phase == Phase.KEY_EXCHANGE_SERVER
    assert protocol._opts.remote_public_key is None
    assert protocol._opts.shared_secret is None


def test_recv_all_survives_blocking_io_error_mid_message(monkeypatch):
    # Simulates a non-blocking socket where the body of a large message (e.g. system
    # properties) has not fully arrived yet. recv() raises BlockingIOError partway through
    # the read; recv_all must wait and resume instead of discarding the bytes already read
    # (losing them desyncs the length-prefixed framing and causes MAC check failures on
    # subsequent messages).
    monkeypatch.setattr(select, "select", lambda *args, **kwargs: ([], [], []))

    protocol = Protocol(use_encryption=False)
    body = b"0123456789"
    header = struct.pack(">1I", len(body))

    sock = mock.Mock()
    sock.recv.side_effect = [
        header,             # MSG_PEEK check that a full length header is available
        header,             # actual consume of the length header
        body[:4],           # first part of the body arrives
        BlockingIOError(),  # rest of the body is not available yet
        body[4:],           # rest of the body finally arrives
    ]

    result = protocol.recv_all(sock)

    assert result == body


def test_recv_all_returns_none_on_closed_socket_mid_message():
    protocol = Protocol(use_encryption=False)
    body = b"0123456789"
    header = struct.pack(">1I", len(body))

    sock = mock.Mock()
    sock.recv.side_effect = [
        header,
        header,
        body[:4],
        b"",  # socket closed before the rest of the body arrived
    ]

    result = protocol.recv_all(sock)

    assert result is None


def _nonblocking_pair():
    import socket
    left, right = socket.socketpair()
    left.setblocking(False)
    return left, right


def test_send_is_not_blocked_while_receive_waits_for_rest_of_message(monkeypatch):
    # Regression: send_all and recv_all shared one lock, so a stalled partial receive on the listener thread
    # froze the UI thread the next time it sent anything (e.g. the system-status refresh timer).
    import threading
    import controller.services.messaging.Protocol as protocol_module

    monkeypatch.setattr(protocol_module, "PARTIAL_MESSAGE_TIMEOUT_SECONDS", 3)
    protocol = Protocol(use_encryption=False)
    client, server = _nonblocking_pair()
    try:
        server.sendall(struct.pack(">1I", 100) + b"only part of the body")
        receiver = threading.Thread(target=lambda: _swallow_framing_error(protocol, client), daemon=True)
        receiver.start()
        threading.Event().wait(0.2)

        sender = threading.Thread(target=protocol.send_all, args=(client, b"ping"), daemon=True)
        sender.start()
        sender.join(timeout=1.0)

        assert not sender.is_alive(), "send_all blocked behind a pending recv_all"
        receiver.join(timeout=5.0)
    finally:
        client.close()
        server.close()


def _swallow_framing_error(protocol, sock):
    from controller.services.messaging.Protocol import ProtocolFramingError
    try:
        protocol.recv_all(sock)
    except ProtocolFramingError:
        pass


def test_recv_all_rejects_impossible_length_header_immediately():
    # A desynced stream turns message text into a length header, e.g. b'"}}\n' -> ~578 MB.
    import pytest
    from controller.services.messaging.Protocol import ProtocolFramingError

    protocol = Protocol(use_encryption=False)
    client, server = _nonblocking_pair()
    try:
        server.sendall(b'"}}\n' + b"trailing")
        with pytest.raises(ProtocolFramingError):
            protocol.recv_all(client)
    finally:
        client.close()
        server.close()


def test_recv_all_accepts_length_of_large_welcome_entries():
    # GET_ALL_WELCOME_ENTRIES with two large system images inlined measured 159,383,536 bytes.
    protocol = Protocol(use_encryption=False)
    client, server = _nonblocking_pair()
    try:
        server.sendall(struct.pack(">1I", 159_383_536))
        server.close()
        select.select([client], [], [], 1.0)
        assert protocol.recv_all(client) is None
    finally:
        client.close()


def test_recv_all_rejects_length_header_starting_with_a_space():
    from controller.services.messaging.Protocol import ProtocolFramingError

    protocol = Protocol(use_encryption=False)
    client, server = _nonblocking_pair()
    try:
        server.sendall(b" \x00\x00\x00")
        select.select([client], [], [], 1.0)
        with pytest.raises(ProtocolFramingError):
            protocol.recv_all(client)
    finally:
        client.close()
        server.close()


def test_recv_all_gives_up_on_partial_message_that_never_completes(monkeypatch):
    import time
    import pytest
    import controller.services.messaging.Protocol as protocol_module
    from controller.services.messaging.Protocol import ProtocolFramingError

    monkeypatch.setattr(protocol_module, "PARTIAL_MESSAGE_TIMEOUT_SECONDS", 1)
    protocol = Protocol(use_encryption=False)
    client, server = _nonblocking_pair()
    try:
        server.sendall(struct.pack(">1I", 50) + b"short")
        started = time.monotonic()
        with pytest.raises(ProtocolFramingError):
            protocol.recv_all(client)
        assert time.monotonic() - started < 5
    finally:
        client.close()
        server.close()


def test_send_all_releases_lock_when_socket_is_disconnected():
    # Regression: getpeername() ran before the try/finally, so a disconnected socket leaked the lock forever.
    from tools.network_message_container import MessageContainer

    protocol = Protocol(use_encryption=False, message_container=MessageContainer())
    client, server = _nonblocking_pair()
    server.close()
    client.close()

    with pytest.raises(OSError):
        protocol.send_all(client, b"first")
    with pytest.raises(OSError):
        protocol.send_all(client, b"second")  # would deadlock if the first call leaked the lock


@pytest.mark.parametrize("encrypted", [False, True])
def test_large_nonblocking_send_preserves_frames_under_backpressure(encrypted):
    import socket
    import threading
    import time

    sender = Protocol(use_encryption=encrypted)
    receiver = Protocol(use_encryption=encrypted)
    if encrypted:
        sender._opts.shared_secret = receiver._opts.shared_secret = "0123456789abcdef"
    client, server = _nonblocking_pair()
    client.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 4096)
    server.setblocking(False)
    payload = bytes(range(256)) * 8192
    received, errors = [], []

    def read():
        try:
            time.sleep(0.1)
            for _ in range(2):
                while not select.select([server], [], [], 1)[0]:
                    pass
                received.append(receiver.recv_all(server))
        except Exception as error:
            errors.append(error)

    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    try:
        sender.send_all(client, payload)
        sender.send_all(client, b"next frame")
        reader.join(timeout=10)
        assert not reader.is_alive()
        assert not errors
        assert received == [payload, b"next frame"]
    finally:
        client.close()
        server.close()


def test_send_resumes_after_partial_write_and_would_block(monkeypatch):
    written = bytearray()
    attempts = iter([2, BlockingIOError(), InterruptedError(), 3, 100])
    sock = mock.Mock()

    def send(data):
        attempt = next(attempts)
        if isinstance(attempt, Exception):
            raise attempt
        count = min(attempt, len(data))
        written.extend(data[:count])
        return count

    sock.send.side_effect = send
    monkeypatch.setattr(select, "select", lambda *args: ([], [sock], []))
    Protocol().send_all(sock, b"payload")
    assert written == struct.pack(">1I", 7) + b"payload"


def test_send_timeout_closes_network_and_reports_failure(monkeypatch):
    from controller.services.network_service import NetworkService
    import controller.services.messaging.Protocol as protocol_module

    monkeypatch.setattr(protocol_module, "PARTIAL_MESSAGE_TIMEOUT_SECONDS", -1)
    network = NetworkService(Protocol())
    network._socket = mock.Mock()
    network._socket.send.side_effect = BlockingIOError()
    network._ready = True
    with pytest.raises(TimeoutError):
        network.send_bytes(b"payload")
    assert not network.is_ready()
    network._socket.close.assert_called_once()
