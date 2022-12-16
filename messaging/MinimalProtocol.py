import os
import struct
from enum import Enum

from Crypto.Cipher import AES
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives.serialization import load_pem_public_key

from services.PropertiesService import PropertiesService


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
