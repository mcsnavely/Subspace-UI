# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json
import unittest
from time import sleep
from unittest import mock

from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.services.messaging.MinimalProtocol import MinimalProtocol
from controller.services.messaging.SocketMonitor import SocketMonitor


def test_large_response_is_parsed_once_for_all_listeners():
    message = json.dumps({"requestId": "large", "payload": "A" * 1_000_000})
    monitor = SocketMonitor(None, None)
    delivered = []
    for index in range(40):
        monitor.add_listener(MessageMatcherBuilder(False).having(
            "requestId", "large" if index == 39 else str(index)).build(), delivered.append, False)
    monitor._SocketMonitor__received_messages.append(message)
    with mock.patch("json.loads", wraps=json.loads) as loads:
        monitor._SocketMonitor__deliver_message()
    assert loads.call_count == 1
    assert delivered == [message]


class TestSocketMonitor(unittest.TestCase):

    @staticmethod
    def to_base64_string(text):
        text_bytes = text.encode("utf-8")
        base64_bytes = base64.b64encode(text_bytes)
        return base64_bytes.decode("utf-8")

    @staticmethod
    def setup_socket(mock_socket, message):
        mock_socket.recv.return_value = bytes(message.encode("utf-8"))
        mock_socket.fileno.return_value = 101

    def test_instantiation(self):
        sm = SocketMonitor(None, None)
        self.assertIsNotNone(sm)

    @mock.patch('socket.socket', autospec=True)
    def test_finds_single_match(self, mock_socket):
        test_message = "{ \"requestId\": \"123\" }"
        self.setup_socket(mock_socket, test_message)
        self.message = None
        self.message_count = 0

        sm = SocketMonitor(MinimalProtocol(), mock_socket)
        sm.add_listener(MessageMatcherBuilder(False).having("requestId", "123").build(), self.message_received, False)

        sm.listen()
        sleep(0.5)
        sm.stop_listening()

        self.assertIsNotNone(self.message)
        self.assertEqual(self.message, test_message)
        self.assertEqual(len(sm.get_undelivered_messages()), 0)
        self.assertTrue(self.message_count >= 1)

    @mock.patch('socket.socket', autospec=True)
    def test_finds_single_match_multiple_listeners(self, mock_socket):
        test_message = "{ \"requestId\": \"123\" }"
        self.setup_socket(mock_socket, test_message)
        self.message = None
        self.message_count = 0

        sm = SocketMonitor(MinimalProtocol(), mock_socket)
        sm.add_listener(MessageMatcherBuilder(False).having("requestId", "123").build(), self.message_received, False)
        sm.add_listener(MessageMatcherBuilder(False).having("requestId", "123").build(), self.message_received, False)

        sm.listen()
        sleep(0.5)
        sm.stop_listening()

        self.assertIsNotNone(self.message)
        self.assertEqual(self.message, test_message)
        self.assertEqual(len(sm.get_undelivered_messages()), 0)
        self.assertTrue(self.message_count >= 2)

    @mock.patch('socket.socket', autospec=True)
    def test_no_match(self, mock_socket):
        test_message = "{ \"requestId\": \"456\" }"
        self.setup_socket(mock_socket, test_message)
        self.message = None
        self.message_count = 0

        sm = SocketMonitor(MinimalProtocol(), mock_socket)
        sm.add_listener(MessageMatcherBuilder(False).having("requestId", "123").build(), self.message_received, False)

        sm.listen()
        sm.stop_listening()

        self.assertIsNone(self.message)
        self.assertTrue(len(sm.get_undelivered_messages()) >= 1)
        self.assertEqual(0, self.message_count)

    @mock.patch('socket.socket', autospec=True)
    def test_raise_when_listen_called_more_than_once(self, mock_socket):
        test_message = "{ \"requestId\": \"456\" }"
        self.setup_socket(mock_socket, test_message)
        self.message = None
        self.message_count = 0

        sm = SocketMonitor(MinimalProtocol(), mock_socket)
        sm.add_listener(MessageMatcherBuilder(False).having("requestId", "123").build(), self.message_received, False)

        # select() on the mock's fake descriptor would fail and end the thread before the second listen().
        with mock.patch("controller.services.messaging.SocketMonitor.select.select", return_value=([], [], [])):
            sm.listen()
            with self.assertRaises(Exception):
                sm.listen()
            sm.stop_listening()

        self.assertIsNone(self.message)
        self.assertTrue(len(sm.get_undelivered_messages()) >= 1)
        self.assertEqual(0, self.message_count)

    @mock.patch('socket.socket', autospec=True)
    def test_late_comer_finds_match(self, mock_socket):
        test_message = "{ \"requestId\": \"123\" }"
        self.setup_socket(mock_socket, test_message)
        self.message = None
        self.message_count = 0

        sm = SocketMonitor(MinimalProtocol(), mock_socket)
        sm.listen()
        sleep(0.001)
        self.assertTrue(len(sm.get_undelivered_messages()) >= 1)

        sm.add_listener(MessageMatcherBuilder(False).having("requestId", "123").build(), self.message_received, False)
        sm.stop_listening()

        self.assertIsNotNone(self.message)
        self.assertEqual(self.message, test_message)
        self.assertTrue(self.message_count > 0)

    def message_received(self, message):
        self.message_count += 1
        self.message = message
        print("RECEIVED MESSAGE  --->  ", message)


if __name__ == '__main__':
    unittest.main()
