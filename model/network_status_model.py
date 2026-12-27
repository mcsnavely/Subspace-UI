from PyQt6.QtCore import pyqtSignal, QObject


class NetworkStatusModel(QObject):
    network_status_model_changed = pyqtSignal(object)

    def __init__(self):
        super().__init__()
        self.__connected = False

    @property
    def connected(self):
        return self.__connected

    @connected.setter
    def connected(self, value):
        if value != self.__connected:
            self.__connected = value
            self.network_status_model_changed.emit(None)

