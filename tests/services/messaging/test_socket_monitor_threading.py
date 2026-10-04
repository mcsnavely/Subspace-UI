
from controller.services.messaging.SocketMonitor import SocketMonitor


class DummyMatcher:
    def __init__(self, expected):
        self.expected = expected

    def matches(self, message):
        return message == self.expected


def test_transient_listener_receives_message_and_is_removed():
    monitor = SocketMonitor(protocol=None, sock=None)

    # Simulate monitor actively listening
    monitor._SocketMonitor__listening = True

    # prepare a message and push it into the internal undelivered queue under lock
    test_message = b"TEST_MESSAGE"
    with monitor._SocketMonitor__lock:
        monitor._SocketMonitor__received_messages.append(test_message)

    called = []

    def callback(msg):
        called.append(msg)

    matcher = DummyMatcher(test_message)

    # add transient listener and expect it to be invoked and then removed
    monitor.add_listener(matcher, callback, is_transient=True)

    # callback should have been called once with the test message
    assert called == [test_message]

    # transient listener list should no longer contain the listener
    with monitor._SocketMonitor__lock:
        # Ensure no listeners remain that match our matcher & callback tuple
        assert all(l[0] != matcher or l[1] != callback for l in monitor._SocketMonitor__transient_listeners)



def test_listener_drops_connection_when_stream_is_out_of_sync():
    import socket
    import time
    from controller.services.messaging.Protocol import Protocol
    from controller.services.messaging.SocketMonitor import SocketMonitor

    client, server = socket.socketpair()
    monitor = SocketMonitor(Protocol(use_encryption=False), client)
    try:
        monitor.listen()
        server.sendall(b'"}}\n' + b"garbage")
        deadline = time.monotonic() + 3
        while client.fileno() != -1 and time.monotonic() < deadline:
            time.sleep(0.05)
        assert client.fileno() == -1, "listener should close a desynced connection"
    finally:
        monitor.stop_listening()
        server.close()


def test_listener_stops_when_peer_closes_connection():
    import socket
    import time
    from controller.services.messaging.Protocol import Protocol
    from controller.services.messaging.SocketMonitor import SocketMonitor

    client, server = socket.socketpair()
    monitor = SocketMonitor(Protocol(use_encryption=False), client)
    try:
        monitor.listen()
        server.close()
        deadline = time.monotonic() + 3
        while client.fileno() != -1 and time.monotonic() < deadline:
            time.sleep(0.05)
        assert client.fileno() == -1, "listener should stop instead of spinning on a closed socket"
    finally:
        monitor.stop_listening()
