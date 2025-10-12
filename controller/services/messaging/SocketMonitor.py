import select
import typing
from socket import socket
from threading import Thread

from controller.services.messaging import MessageMatcher

MATCHER = 0
CALLBACK = 1


# keep an internal queue of received messages and remove them from the queue only when delivered to a listener.
class SocketMonitor:

    def __init__(self, protocol, sock: socket):
        if sock is not None:
            sock.setblocking(False)
        self.__sock = sock
        self.__protocol = protocol
        self.__listeners: (MessageMatcher, typing.Callable[[any], any]) = []
        self.__transient_listeners: (MessageMatcher, typing.Callable[[any], any]) = []
        self.__listening = False
        self.__listen_thread = None
        self.__received_messages = []

    def set_socket(self, sock: socket):
        if sock is not None:
            sock.setblocking(False)
        self.__sock = sock

    # adds a listener for a message matched by matcher.  if match, call the listener object passing
    # the matching message.  Repeat for all listeners.
    # i MUST use SELECT to use the socket in non-blocking asynchronous mode (i.e. so it doesn't lock
    # the whole program waiting for input.)
    # The listener callback should be a function taking a single parameter -- the message
    def add_listener(self, matcher, listener_callback, is_transient: bool):
        if is_transient:
            self.__transient_listeners.append((matcher, listener_callback))
        else:
            self.__listeners.append((matcher, listener_callback))
        self.__deliver_message()

    def listen(self):
        if self.__listen_thread is not None:
            raise Exception("There is already a thread listening!")
        self.__listen_thread = Thread(target=self.__listen, daemon=True)
        self.__listen_thread.start()

    def __listen(self):
        if self.__sock is None or self.__protocol is None:
            return
        self.__listening = True

        try:
            timeout = 0
            self.__sock.setblocking(True)
            while self.__listening:
                # wait for input from socket...
                input_ready, output_ready, exception_ready = select.select([self.__sock], [], [], timeout)
                if not (input_ready or output_ready or exception_ready):
                    continue
                for inSock in input_ready:
                    message = self.__protocol.recv_all(inSock)
                    if message is not None:
                        self.__received_messages.append(message)
                        self.__deliver_message(msg=message)

        finally:
            self.__sock.close()

    def __deliver_message(self, msg=None):
        if not self.__listening:
            return
        messages_to_remove = []
        listeners_to_remove = []

        if msg is None:
            # late-comers will check the undelivered messages for matches
            for undelivered_message in self.__received_messages:
                remove_message = self.__deliver_message_to_listeners(undelivered_message)
                if remove_message:
                    messages_to_remove.append(undelivered_message)
                remove_listeners = self.__deliver_message_to_transient_listeners(undelivered_message)
                for listener_to_remove in remove_listeners:
                    listeners_to_remove.append(listener_to_remove)
        else:
            remove_message = self.__deliver_message_to_listeners(msg)
            if remove_message:
                messages_to_remove.append(msg)
            remove_listeners = self.__deliver_message_to_transient_listeners(msg)
            for listener_to_remove in remove_listeners:
                listeners_to_remove.append(listener_to_remove)

        for message_to_remove in messages_to_remove:
            if message_to_remove in self.__received_messages:
                self.__received_messages.remove(message_to_remove)
        for listener_to_remove in listeners_to_remove:
            if listener_to_remove in self.__transient_listeners:
                self.__transient_listeners.remove(listener_to_remove)

    def __deliver_message_to_listeners(self, message) -> bool:
        delete_me = False
        for matcher_listener in self.__listeners:
            if matcher_listener[MATCHER].matches(message):
                matcher_listener[CALLBACK](message)
                delete_me = True
        return delete_me

    def __deliver_message_to_transient_listeners(self, message) -> []:
        delete_listeners = []
        for matcher_listener in self.__transient_listeners:
            if matcher_listener[MATCHER].matches(message):
                matcher_listener[CALLBACK](message)
                delete_listeners.append(matcher_listener)
        return delete_listeners

    def stop_listening(self):
        self.__listening = False
        if self.__listen_thread is not None:
            self.__listen_thread.join()

    def get_undelivered_messages(self):
        return self.__received_messages
