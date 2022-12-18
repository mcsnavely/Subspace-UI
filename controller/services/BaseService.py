from PyQt5.QtCore import QObject


class BaseService(QObject):

    def __init__(self, network_service):
        super().__init__()
        self._network = network_service

    def add_message_listener(self, matcher, listener_callback):
        self._network.add_message_listener(matcher, listener_callback)

