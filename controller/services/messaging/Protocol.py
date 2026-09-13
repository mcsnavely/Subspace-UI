from __future__ import annotations

import base64
import os
import select
import struct
from enum import Enum
from socket import MSG_PEEK
from threading import Lock

from Crypto.Cipher import AES
from Crypto.Cipher import PKCS1_v1_5
from Crypto.PublicKey import RSA
from Crypto.Random import get_random_bytes
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import load_pem_public_key

from controller.services.messaging.MessageCreator import MessageCreator


class Phase(Enum):
    KEY_EXCHANGE_SERVER = 1
    KEY_EXCHANGE_CLIENT = 2
    SHARED_SECRET = 3
    COMPLETE = 4


class Options:

    def __init__(self, use_encryption=False, private_key=None, public_key=None):
        self.use_encryption = use_encryption
        self.private_key = private_key
        self.public_key = public_key
        self.remote_public_key = None
        self.shared_secret = None
        self.phase = Phase.KEY_EXCHANGE_SERVER


# clear message: nnnnJSON message in the clear with base64-encoded payload
# encrypted message: nnnn... encrypted content ...
class Protocol:

    def __init__(self, use_encryption=False, message_container=None):
        super().__init__()
        self.__lock = Lock()
        self._message_container = message_container
        if use_encryption:
            # generate private/public key pair
            key_pair = rsa.generate_private_key(backend=default_backend(), public_exponent=65537, key_size=2048)
            self._opts = Options(True,
                                 private_key=key_pair.private_bytes(
                                     encoding=serialization.Encoding.PEM,
                                     format=serialization.PrivateFormat.TraditionalOpenSSL,
                                     encryption_algorithm=serialization.NoEncryption()),
                                 public_key=key_pair.public_key())
        else:
            self._opts = Options()

    @staticmethod
    def __encrypt_aes_gcm(msg, password):
        iv = os.urandom(12)
        aes_cipher = AES.new(bytes(password, "utf8"), AES.MODE_GCM, iv)
        ciphertext, auth_tag = aes_cipher.encrypt_and_digest(msg)
        return ciphertext, aes_cipher.nonce, auth_tag

    @staticmethod
    def __decrypt_aes_gcm(encrypted_msg, password):
        iv = encrypted_msg[:12]
        ciphertext = encrypted_msg[12:-16]
        auth_tag = encrypted_msg[-16:]
        aes_cipher = AES.new(bytes(password, "utf8"), AES.MODE_GCM, iv)
        try:
            plaintext = aes_cipher.decrypt_and_verify(ciphertext, auth_tag)
            return plaintext
        except Exception as e:
            print(e)

    def login_to_subspace(self, socket, user_id="8", user_name="AdminGUI User", password="letmein", req_id="UI_LOGIN_1"):
        login_message = MessageCreator.create_socket_message(req_id, "ConnectionHandler", "LOGON",
                                                             "{ \"username\": \"" + user_name + "\", \"userId\": "
                                                             "\"" + user_id + "\", \"password\": \"" + password + "\" }")
        self.send_all(socket, login_message)

    def connect_as_client(self, socket):
        if not self._opts.use_encryption:
            self._opts.phase = Phase.COMPLETE
            return True

        if self._opts.phase == Phase.KEY_EXCHANGE_SERVER:
            server_key_bytes = self.recv_all(socket)
            self._opts.remote_public_key = load_pem_public_key(server_key_bytes)
            if isinstance(self._opts.remote_public_key, rsa.RSAPublicKey):
                self._opts.phase = Phase.KEY_EXCHANGE_CLIENT
                return False
            else:
                self._opts.phase = Phase.COMPLETE
                raise Exception("there was a problem with the server's public key")

        elif self._opts.phase == Phase.KEY_EXCHANGE_CLIENT:
            self.send_all(socket, self._opts.public_key.public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo))
            self._opts.phase = Phase.SHARED_SECRET
            return False

        elif self._opts.phase == Phase.SHARED_SECRET:
            encrypted_secret_bytes = self.recv_all(socket)
            encrypted_secret_bytes = base64.b64decode(encrypted_secret_bytes)
            sentinel = get_random_bytes(16)
            key = RSA.import_key(self._opts.private_key)
            cipher = PKCS1_v1_5.new(key)
            secret = cipher.decrypt(encrypted_secret_bytes, sentinel)
            if secret == sentinel:
                raise Exception("secret decryption failed")
            self._opts.shared_secret = secret.decode("utf-8")
            self._opts.phase = Phase.COMPLETE
            return True

    def connect_as_server(self):
        if not self._opts.use_encryption:
            self._opts.phase = Phase.COMPLETE
            return True

    # the correctly formatted encrypted message is: 12-byte nonce, encrypted data, mac (or auth tag)
    def send_all(self, socket, message):
        self.__lock.acquire()

        if self._message_container is not None:
            self._message_container.add_message(message, socket.getpeername(), False)

        try:
            if self._opts.shared_secret is not None and self._opts.use_encryption is True:
                data = self.__encrypt_aes_gcm(message, self._opts.shared_secret)
                message = data[1] + data[0] + data[2]
                message = base64.b64encode(message)

            socket.sendall(struct.pack(">1I", len(message)) + message)
        except OSError as e:
            print(e)
        finally:
            self.__lock.release()

    def recv_all(self, socket) -> bytes | None:
        self.__lock.acquire()
        try:
            pkt = socket.recv(4, MSG_PEEK)
            x = len(pkt)
            if x < 4:
                return None

            leng_tup = struct.unpack_from(">1I", socket.recv(4))
            leng = leng_tup[0]

            # Read exactly the framed payload length; recv() can return partial chunks,
            # and a non-blocking socket can also raise BlockingIOError while the rest of a
            # large message (e.g. system properties) is still in flight. Wait for the socket
            # to become readable again instead of discarding bytes already read -- losing them
            # here desyncs the length-prefixed framing and causes MAC check failures downstream.
            remaining = leng
            message = b''
            while remaining > 0:
                try:
                    chunk = socket.recv(min(4096, remaining))
                except BlockingIOError:
                    select.select([socket], [], [], 1.0)
                    continue
                if not chunk:
                    return None
                message += chunk
                remaining -= len(chunk)

            if self._opts.shared_secret is not None and self._opts.use_encryption is True:
                message = base64.b64decode(message)
                message = self.__decrypt_aes_gcm(message, self._opts.shared_secret)

            if self._message_container is not None:
                self._message_container.add_message(message, socket.getpeername(), True)
            return message

        except (BrokenPipeError, ConnectionResetError):
            return None
        except Exception:
            return None
        finally:
            self.__lock.release()
