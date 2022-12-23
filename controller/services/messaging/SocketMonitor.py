import select
from threading import Thread

MATCHER = 0
CALLBACK = 1


# keep an internal queue of received messages and remove them from the queue only when delivered to a listener.
class SocketMonitor:

    def __init__(self, protocol, sock):
        if sock is not None:
            sock.setblocking(False)
        self.__sock = sock
        self.__protocol = protocol
        self.__listeners = []
        self.__listening = False
        self.__listen_thread = None
        self.__received_messages = []

    # adds a listener for a message matched by matcher.  if match, call the listener object passing
    # the matching message.  Repeat for all listeners.
    # i MUST use SELECT to use the socket in non-blocking asynchronous mode (i.e. so it doesn't lock
    # the whole program waiting for input.)
    # The listener callback should be a function taking a single parameter -- the message
    def add_listener(self, matcher, listener_callback):
        self.__listeners.append((matcher, listener_callback))

        # late-comers will check the undelivered messages for matches
        for undelivered_message in self.__received_messages:
            self.__deliver_message_to_listeners(undelivered_message)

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
            self.__sock.setblocking(1)
            while self.__listening:
                # wait for input from socket...
                input_ready, output_ready, exception_ready = select.select([self.__sock], [], [], timeout)
                if not (input_ready or output_ready or exception_ready):
                    continue
                for inSock in input_ready:
                    message = self.__protocol.recv_all(inSock)
                    if message is not None:
                        self.__received_messages.append(message)
                        self.__deliver_message_to_listeners(message)

        finally:
            self.__sock.close()

    def __deliver_message_to_listeners(self, message):
        deleted = False
        for matcher_listener in self.__listeners:
            if matcher_listener[MATCHER].matches(message):
                matcher_listener[CALLBACK](message)
                if not deleted:
                    self.__received_messages.remove(message)
                    deleted = True

    def stop_listening(self):
        self.__listening = False
        if self.__listen_thread is not None:
            self.__listen_thread.join()

    def get_undelivered_messages(self):
        return self.__received_messages

