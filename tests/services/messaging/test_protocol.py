import select
import struct
from unittest import mock

from controller.services.messaging.Protocol import Protocol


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
