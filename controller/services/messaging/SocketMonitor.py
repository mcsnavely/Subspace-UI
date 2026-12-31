# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import select
import json
import typing
from socket import socket, MSG_PEEK
import threading
from threading import Thread
import logging

from controller.services.messaging import MessageMatcher
from controller.services.messaging.MessageMatcher import MessageMatcher as JsonMessageMatcher
from controller.services.messaging.Protocol import ProtocolFramingError

MATCHER = 0
CALLBACK = 1
logger = logging.getLogger(__name__)


# keep an internal queue of received messages and remove them from the queue only when delivered to a listener.
class SocketMonitor:

    def __init__(self, protocol, sock: socket, on_connection_lost=None):
        if sock is not None:
            sock.setblocking(False)
        self.__sock = sock
        self.__protocol = protocol
        self.__listeners: typing.List[typing.Tuple[MessageMatcher, typing.Callable[[typing.Any], typing.Any]]] = []
        self.__transient_listeners: typing.List[typing.Tuple[MessageMatcher, typing.Callable[[typing.Any], typing.Any]]] = []
        self.__listening = False
        self.__listen_thread = None
        self.__received_messages = []
        # lock to protect access to listener lists and received messages
        self.__lock = threading.Lock()
        # event to stop the listening loop promptly without orphaning the thread
        self.__stop_event = threading.Event()
        self.__on_connection_lost = on_connection_lost
        self.__closing = False

    def set_socket(self, sock: socket):
        if sock is not None:
            sock.setblocking(False)
        with self.__lock:
            self.__sock = sock

    # adds a listener for a message matched by matcher.  if match, call the listener object passing
    # the matching message.  Repeat for all listeners.
    # i MUST use SELECT to use the socket in non-blocking asynchronous mode (i.e. so it doesn't lock
    # the whole program waiting for input.)
    # The listener callback should be a function taking a single parameter -- the message
    def add_listener(self, matcher, listener_callback, is_transient: bool):
        with self.__lock:
            if is_transient:
                self.__transient_listeners.append((matcher, listener_callback))
            else:
                self.__listeners.append((matcher, listener_callback))
        # attempt delivery of any undelivered messages to the newly added listener(s)
        # delivery will copy state under lock and execute callbacks without holding the lock
        self.__deliver_message()

    def listen(self):
        if self.__listen_thread is not None and self.__listen_thread.is_alive():
            raise Exception("There is already a thread listening!")
        self.__stop_event.clear()
        self.__closing = False
        self.__listen_thread = Thread(target=self.__listen, daemon=True)
        self.__listen_thread.start()

    def __listen(self):
        # socket and protocol are required for active listening
        if self.__sock is None or self.__protocol is None:
            return
        self.__listening = True

        try:
            timeout = 0.01

            # Perform one immediate non-blocking read attempt so messages already available
            # at startup are captured quickly for late-listener scenarios.
            self.__recv_and_deliver(self.__sock)

            while self.__listening and not self.__stop_event.is_set():
                # wait for input from socket...
                try:
                    input_ready, output_ready, exception_ready = select.select([self.__sock], [], [], timeout)
                except (OSError, ValueError):
                    if not self.__closing:
                        logger.warning("Socket monitoring failed; connection was lost.", exc_info=True)
                    break
                if not (input_ready or output_ready or exception_ready):
                    continue
                for inSock in input_ready:
                    self.__recv_and_deliver(inSock)

        finally:
            self.__listening = False
            try:
                if self.__sock:
                    self.__sock.close()
            except Exception:
                pass
            if not self.__closing and self.__on_connection_lost is not None:
                self.__on_connection_lost()

    def __recv_and_deliver(self, in_sock):
        try:
            message = self.__protocol.recv_all(in_sock)
        except ProtocolFramingError as error:
            # Message boundaries are lost; every later read would be garbage, so drop the connection.
            print("Closing connection: " + str(error))
            self.__listening = False
            self.__stop_event.set()
            return
        except (BlockingIOError, InterruptedError):
            return
        except OSError:
            logger.warning("Socket read failed; connection was lost.", exc_info=True)
            self.__listening = False
            self.__stop_event.set()
            return
        except Exception:
            return

        if message is None and self.__peer_closed(in_sock):
            # select() reports a closed socket as permanently readable; stop instead of spinning.
            self.__listening = False
            self.__stop_event.set()
            return

        if message is not None:
            with self.__lock:
                self.__received_messages.append(message)
            # deliver the specific message (will copy listeners under lock)
            self.__deliver_message(msg=message)

    @staticmethod
    def __peer_closed(in_sock) -> bool:
        try:
            return in_sock.recv(1, MSG_PEEK) == b''
        except (BlockingIOError, InterruptedError):
            return False
        except OSError:
            return True

    def __deliver_message(self, msg=None):
        # Copy current state under lock to avoid holding the lock while executing callbacks.
        # This allows late-listener catch-up delivery of queued messages even if the
        # listening loop has not flipped __listening to True yet.
        with self.__lock:
            if msg is None:
                if not self.__listening and not self.__received_messages:
                    return
                messages = list(self.__received_messages)
            else:
                messages = [msg]
            listeners = list(self.__listeners)
            transient_listeners = list(self.__transient_listeners)

        messages_to_remove = []
        listeners_to_remove = []

        # Execute callbacks without holding the lock
        for undelivered_message in messages:
            try:
                parsed_message = json.loads(undelivered_message)
            except (json.JSONDecodeError, UnicodeDecodeError, TypeError):
                parsed_message = None

            def matches(matcher):
                if isinstance(matcher, JsonMessageMatcher):
                    return matcher.matches(undelivered_message, parsed_message=parsed_message)
                return matcher.matches(undelivered_message)

            # persistent listeners
            remove_message = False
            for matcher_listener in listeners:
                try:
                    if matches(matcher_listener[MATCHER]):
                        matcher_listener[CALLBACK](undelivered_message)
                        remove_message = True
                except Exception:
                    # swallow callback exceptions to avoid killing the monitor thread
                    continue

            # transient listeners
            for matcher_listener in transient_listeners:
                try:
                    if matches(matcher_listener[MATCHER]):
                        matcher_listener[CALLBACK](undelivered_message)
                        listeners_to_remove.append(matcher_listener)
                        remove_message = True
                except Exception:
                    continue

            # Mark for removal if ANY listener (persistent or transient) matched
            if remove_message:
                messages_to_remove.append(undelivered_message)

        # Now remove matched messages and transient listeners under lock
        with self.__lock:
            for message_to_remove in messages_to_remove:
                if message_to_remove in self.__received_messages:
                    try:
                        self.__received_messages.remove(message_to_remove)
                    except ValueError:
                        pass

            for listener_to_remove in listeners_to_remove:
                if listener_to_remove in self.__transient_listeners:
                    try:
                        self.__transient_listeners.remove(listener_to_remove)
                    except ValueError:
                        pass

    def __deliver_message_to_listeners(self, message) -> bool:
        # backward compatibility (not used by new delivery path)
        delete_me = False
        with self.__lock:
            listeners = list(self.__listeners)
        for matcher_listener in listeners:
            if matcher_listener[MATCHER].matches(message):
                try:
                    matcher_listener[CALLBACK](message)
                except Exception:
                    pass
                delete_me = True
        return delete_me

    def __deliver_message_to_transient_listeners(self, message) -> list:
        # backward compatibility (not used by new delivery path)
        delete_listeners = []
        with self.__lock:
            transient = list(self.__transient_listeners)
        for matcher_listener in transient:
            if matcher_listener[MATCHER].matches(message):
                try:
                    matcher_listener[CALLBACK](message)
                except Exception:
                    pass
                delete_listeners.append(matcher_listener)
        return delete_listeners

    def stop_listening(self):
        self.__closing = True
        self.__listening = False
        self.__stop_event.set()
        if self.__listen_thread is not None and self.__listen_thread is not threading.current_thread():
            self.__listen_thread.join(timeout=2.0)
            self.__listen_thread = None

    def get_undelivered_messages(self):
        with self.__lock:
            return list(self.__received_messages)
