from copy import deepcopy

from PyQt6.QtCore import QObject, pyqtSignal


class RemoteSystemsModel(QObject):
    remote_systems_model_changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.__contents = []

    @property
    def contents(self) -> []:
        return deepcopy(self.__contents)

    @contents.setter
    def contents(self, value):
        self.__contents = value
        self.remote_systems_model_changed.emit()
