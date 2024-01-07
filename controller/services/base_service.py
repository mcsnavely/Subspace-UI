import typing

from PyQt5.QtCore import QObject

from controller.services.messaging import MessageMatcher


class BaseService(QObject):

    def __init__(self, local_network_service):
        super().__init__()
        self._local_network = local_network_service

    def add_message_listener(self, matcher: MessageMatcher, listener_callback: typing.Callable[[any], any]):
        self._local_network.add_message_listener(matcher, listener_callback)

