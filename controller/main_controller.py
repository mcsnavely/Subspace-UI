import json

from controller.services.messaging.MessageCreator import MessageCreator
from controller.services.session.session_factory import SessionFactory


class MainController:

    def __init__(self, local_session):
        self.__local_session = local_session

    def connect_to_subspace(self):
        self.__local_session.connect()

    def shutdown(self):
        try:
            self.__local_session.network.send_bytes(MessageCreator.get_shutdown_message())
        finally:
            SessionFactory.instance().destroy()

    @property
    def network_status_model(self):
        return self.__local_session.network_status_model

