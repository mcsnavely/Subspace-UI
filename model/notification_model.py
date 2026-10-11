from copy import deepcopy

from PyQt5.QtCore import QObject, pyqtSignal


class NotificationModel(QObject):
    notification_model_changed = pyqtSignal()
    new_notifications_received = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.__contents = []

    @property
    def contents(self) -> []:
        return deepcopy(self.__contents)

    @contents.setter
    def contents(self, value):
        self.__contents = value
        self.notification_model_changed.emit()
