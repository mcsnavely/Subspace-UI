from copy import deepcopy

from PyQt5.QtCore import QObject, pyqtSignal


class AvailableServicesModel(QObject):
    available_services_model_changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.__contents = {}

    @property
    def contents(self) -> {}:
        return deepcopy(self.__contents)

    @contents.setter
    def contents(self, value):
        self.__contents = value
        self.available_services_model_changed.emit()
