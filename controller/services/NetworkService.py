import json
import socket

from PyQt5.QtCore import QObject

from controller.services.messaging.SocketMonitor import SocketMonitor


class NetworkService(QObject):

    def __init__(self, protocol):
        super().__init__()
        self.__listeners = []
        self.__ready = False
        self.__socket = None
        self.__protocol = protocol
        self.__socket_monitor = None

    def add_message_listener(self, matcher, listener_callback):
        self.__listeners.append((matcher, listener_callback))

    def connect(self, address, port):
        self.__socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        print("Socket successfully created")

        self.__socket.settimeout(5)
        self.__socket.connect((address, port))
        print("Socket successfully connected")
        self.__ready = True
        self.__handshake()

        self.__socket_monitor = SocketMonitor(self.__protocol, self.__socket)
        for listener_tuple in self.__listeners:
            self.__socket_monitor.add_listener(listener_tuple[0], listener_tuple[1])

        self.__socket_monitor.listen()

    def login(self):
        self.__protocol.login_to_subspace(self.__socket)

    def __handshake(self):
        done = False
        while not done:
            done = self.__protocol.connect_as_client(self.__socket)

    def is_ready(self) -> bool:
        return self.__ready

    def close(self) -> None:
        self.__ready = False
        self.__socket_monitor.stop_listening()
        self.__socket.close()

    def send_object(self, message_object):
        message = json.dumps(message_object)
        self.send_string(message)

    def send_string(self, message_string):
        self.send_bytes(message_string.encode("utf-8"))

    def send_bytes(self, message_bytes):
        try:
            self.__protocol.send_all(self.__socket, message_bytes)
        except Exception as e:
            self.close()
            raise e

    def set_protocol(self, protocol):
        self.__protocol = protocol
