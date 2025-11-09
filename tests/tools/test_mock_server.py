import signal
import unittest
from _socket import SOL_SOCKET, SO_REUSEADDR
from socket import socket, AF_INET, SOCK_STREAM
from time import sleep

from flaky import flaky

from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.services.messaging.Protocol import Protocol
from tests.tools.mock_server import MockServer


@flaky(max_runs=3)
class TestServerTestCase(unittest.TestCase):
    def test_start_connect_send_and_shutdown(self):
        ts = MockServer(Protocol(use_encryption=False))
        ts.startup(7000)

        client_protocol = Protocol(use_encryption=False)
        client = socket(AF_INET, SOCK_STREAM)
        client.setsockopt(SOL_SOCKET, SO_REUSEADDR, 1)
        client.connect(("127.0.0.1", 7000))
        is_connected = client_protocol.connect_as_client(client)
        if not is_connected:
            self.fail("unable to connect to server")

        client_protocol.send_all(client, b"testing 1.. 2.. 3..")
        client.close()
        sleep(1)  # give time for server to process before shutting it down.
        ts.shutdown()

    def test_send_and_response(self):
        ts = MockServer(Protocol(use_encryption=False))
        matcher_response = [
            (MessageMatcherBuilder(False).having("action", "logon").build(), "{ \"response_code\": OK }")]
        ts.startup(7000, matcher_response)

        client_protocol = Protocol(use_encryption=False)
        client = socket(AF_INET, SOCK_STREAM)
        client.setsockopt(SOL_SOCKET, SO_REUSEADDR, 1)
        client.connect(("127.0.0.1", 7000))
        is_connected = client_protocol.connect_as_client(client)
        if not is_connected:
            self.fail("unable to connect to server")

        client_protocol.send_all(client, b"{ \"action\": \"logon\" }")
        resp = client_protocol.recv_all(client)
        print("response -> " + resp.decode("utf-8"))

        client.close()
        sleep(1)  # give time for server to process before shutting it down.
        ts.shutdown()
        self.assertEqual("{ \"response_code\": OK }", resp.decode("utf-8"))

    def handler(self, selfsignum, frame):
        raise IOError("Timeout")

    def test_send_but_no_match_or_response(self):
        ts = MockServer(Protocol(use_encryption=False))
        matcher_response = [
            (MessageMatcherBuilder(False).having("action", "no_match").build(), "{ \"response_code\": OK }")]
        ts.startup(7000, matcher_response)

        client_protocol = Protocol(use_encryption=False)
        client = socket(AF_INET, SOCK_STREAM)
        client.setsockopt(SOL_SOCKET, SO_REUSEADDR, 1)
        client.connect(("127.0.0.1", 7000))
        is_connected = client_protocol.connect_as_client(client)
        if not is_connected:
            self.fail("unable to connect to server")

        client_protocol.send_all(client, b"{ \"action\": \"logon\" }")

        signal.signal(signal.SIGALRM, self.handler)
        signal.alarm(5)

        try:
            resp = client_protocol.recv_all(client)
            self.assertIsNone(resp)
        finally:
            client.close()
            ts.shutdown()


if __name__ == '__main__':
    unittest.main()
