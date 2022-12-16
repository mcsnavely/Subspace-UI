import json
import socket

from PyQt5.QtCore import QObject, pyqtSignal

from messaging.MessageCreator import MessageCreator
from messaging.SocketMonitor import SocketMonitor


class NetworkService(QObject):

    ready_status_changed = pyqtSignal(bool)

    def __init__(self, protocol):
        super().__init__()
        self.__listeners = []
        self.__ready = False
        self.__socket = None
        self.__protocol = protocol
        self.__socket_monitor = None

    def add_message_listener(self, matcher, listener_callback):
        self.__listeners.append((matcher, listener_callback))

    def connect_to_subspace(self, address, port):
        self.__socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        print("Socket successfully created")

        self.__socket.settimeout(5)
        self.__socket.connect((address, port))
        print("the __socket has successfully connected to sub-space")
        self.__handshake()

        self.__socket_monitor = SocketMonitor(self.__protocol, self.__socket)
        for listener_tuple in self.__listeners:
            self.__socket_monitor.add_listener(listener_tuple[0], listener_tuple[1])

        self.__socket_monitor.listen()
        self.__protocol.login_to_subspace(self.__socket)

    def __handshake(self):
        done = False
        while not done:
            done = self.__protocol.connect_as_client(self.__socket)

    def received_logon_response(self, resp):
        resp = json.loads(resp)
        if resp["responseCode"] == 0:
            self.__ready = True
            self.ready_status_changed.emit(self.__ready)

        else:
            raise Exception("Unable to connect to SubSpace -- response code is " + resp["responseCode"])

    def is_ready(self) -> bool:
        return self.__ready

    def close(self) -> None:
        self.__socket_monitor.stop_listening()
        self.__socket.close()

    def shutdown(self):
        self.send_bytes(MessageCreator.get_shutdown_message())
        self.__socket_monitor.stop_listening()
        self.__socket.close()

    def send_object(self, message_object):
        message = json.dumps(message_object)
        self.send_string(message)

    def send_string(self, message_string):
        self.send_bytes(message_string.encode("utf-8"))

    def send_bytes(self, message_bytes):
        self.__protocol.send_all(self.__socket, message_bytes)

    def set_protocol(self, protocol):
        self.__protocol = protocol

