from PyQt5.QtCore import pyqtSignal

from controller.services.BaseService import BaseService


class NotificationService(BaseService):

    notifications_changed = pyqtSignal(dict)

    def __init__(self, network):
        super().__init__(network)

