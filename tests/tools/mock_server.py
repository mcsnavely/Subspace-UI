# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import errno
import select
import time
from _socket import SOL_SOCKET, SO_REUSEADDR
from socket import socket, AF_INET, SOCK_STREAM
from threading import Thread


class MockServer:

    def __init__(self, protocol):
        self.__matcher_response = None
        self.__socket = None
        self.__stop = False
        self.__protocol = protocol
        self.__t = None
        self.__received_messages = []
        self.__con = None

    @property
    def matcher_response(self):
        return self.__matcher_response

    @matcher_response.setter
    def matcher_response(self, value):
        self.__matcher_response = value

    @property
    def port(self):
        return self.__socket.getsockname()[1]

    def startup(self, port, matcher_response=None):
        self.__stop = False
        self.__matcher_response = matcher_response

        # In CI/full-suite runs the previous test's socket can still be releasing.
        # Retry bind briefly to avoid flaky "Address already in use" failures.
        last_error = None
        for _ in range(25):
            sock = socket(AF_INET, SOCK_STREAM)
            sock.setsockopt(SOL_SOCKET, SO_REUSEADDR, 1)
            try:
                sock.bind(("", port))
                self.__socket = sock
                break
            except OSError as ex:
                last_error = ex
                try:
                    sock.close()
                except OSError:
                    pass
                if ex.errno != errno.EADDRINUSE:
                    raise
                time.sleep(0.1)
        else:
            raise last_error

        self.__t = Thread(target=self.__run, daemon=True)
        self.__t.start()

    # if a matcher_response list is passed in, the matchers will be run against all messages received and if a match
    # is found, the corresponding response will be returned.
    # Format: (MessageMatcher/Response) tuple -- the response message must be in string format
    def __run(self):
        self.__socket.listen(1)
        self.__socket.settimeout(0.25)

        try:
            while not self.__stop:
                try:
                    con, address = self.__socket.accept()
                except TimeoutError:
                    continue
                except OSError:
                    break

                con.setsockopt(SOL_SOCKET, SO_REUSEADDR, 1)
                self.__con = con
                print("\nConnection from: " + str(address))

                try:
                    self.__protocol.connect_as_server()
                    while not self.__stop:
                        try:
                            input_ready, output_ready, exception_ready = select.select([con], [], [], 0.25)
                        except OSError:
                            break
                        if not input_ready:
                            continue
                        for inSock in input_ready:
                            message = self.__protocol.recv_all(inSock)
                            if not message:
                                break
                            print("Received message from client.")
                            self.__check_matches(con, message)
                            self.__received_messages.append(message)
                finally:
                    try:
                        con.close()
                    except OSError:
                        pass
                    self.__con = None

        finally:
            try:
                self.__socket.close()
            except OSError:
                pass

        print("Thread stopped")

    def shutdown(self):
        self.__stop = True
        try:
            if self.__con is not None:
                self.__con.close()
        except OSError:
            pass
        try:
            if self.__socket is not None:
                self.__socket.close()
        except OSError:
            pass
        self.__t.join(3.0)

    def get_received_messages(self, matcher=None):
        all_matches = []
        if matcher is None:
            return self.__received_messages
        for message in self.__received_messages:
            if matcher.matches(message):
                all_matches.append(message)
        return all_matches

    def __check_matches(self, con, message):
        if self.__matcher_response is None:
            return
        for mr_tuple in self.__matcher_response:
            if mr_tuple[0].matches(message):
                print("Match found!")
                self.__protocol.send_all(con, mr_tuple[1].encode("utf-8"))
                print("Match sent!")
            else:
                print("Match NOT found!")

    def send_to_client(self, message):
        print("Sending message to client.")
        self.__protocol.send_all(self.__con, message.encode("utf-8"))
