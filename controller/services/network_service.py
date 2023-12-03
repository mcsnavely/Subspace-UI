import json

from controller.services.base_tcp_service import BaseTcpService
from controller.services.listening_service import ListeningService
from controller.services.messaging.SocketMonitor import SocketMonitor


class NetworkService(BaseTcpService, ListeningService):

    def __init__(self, protocol):
        super().__init__(protocol)

    def connect(self, address, port):
        super().connect(address, port)
        self._socket_monitor = SocketMonitor(self._protocol, self._socket)
        for listener_tuple in self._listeners:
            self._socket_monitor.add_listener(listener_tuple[0], listener_tuple[1])

        self._socket_monitor.listen()

    def login(self, req_id, user_id="8", user_name="AdminGUI User", password="letmein"):
        self._protocol.login_to_subspace(self._socket, user_id=user_id, user_name=user_name, password=password, req_id=req_id)

    def send_object(self, message_object):
        message = json.dumps(message_object)
        self.send_string(message)

    def send_string(self, message_string):
        self.send_bytes(message_string.encode("utf-8"))

    def send_bytes(self, message_bytes):
        try:
            self._protocol.send_all(self._socket, message_bytes)
        except Exception as e:
            self.close()
            raise e

