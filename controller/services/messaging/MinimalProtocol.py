from enum import Enum


class Phase(Enum):
    KEY_EXCHANGE_SERVER = 1
    KEY_EXCHANGE_CLIENT = 2
    SHARED_SECRET = 3
    COMPLETE = 4


class MinimalProtocol:

    def __init__(self):
        super().__init__()

    def recv_all(self, socket):
        buf = socket.recv(4096)
        return buf.decode("utf-8")
