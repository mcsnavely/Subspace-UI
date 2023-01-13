import select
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

    @property
    def matcher_response(self):
        return self.__matcher_response

    @matcher_response.setter
    def matcher_response(self, value):
        self.__matcher_response = value

    def startup(self, port, matcher_response=None):
        self.__socket = socket(AF_INET, SOCK_STREAM)
        self.__socket.setsockopt(SOL_SOCKET, SO_REUSEADDR, 1)
        self.__socket.bind(("", port))
        self.__matcher_response = matcher_response

        self.__t = Thread(target=self.__run, daemon=True)
        self.__t.start()

    # if a matcher_response list is passed in, the matchers will be run against all messages received and if a match
    # is found, the corresponding response will be returned.
    # Format: (MessageMatcher/Response) tuple -- the response message must be in string format
    def __run(self):
        self.__socket.listen(1)
        con, address = self.__socket.accept()
        con.setsockopt(SOL_SOCKET, SO_REUSEADDR, 1)
        self.__con = con
        print("\nConnection from: " + str(address))

        try:
            self.__protocol.connect_as_server()
            while not self.__stop:
                input_ready, output_ready, exception_ready = select.select([con], [], [], 0.25)
                if not input_ready:
                    continue
                for inSock in input_ready:
                    message = self.__protocol.recv_all(inSock)
                    if not message:
                        break
                    print("Received message from client: " + message.decode("utf-8"))
                    self.__check_matches(con, message)
                    self.__received_messages.append(message)

        finally:
            con.close()
            self.__socket.close()

        print("Thread stopped")

    def shutdown(self):
        self.__stop = True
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
        print("Sending Message ---> ", message)
        self.__protocol.send_all(self.__con, message.encode("utf-8"))


