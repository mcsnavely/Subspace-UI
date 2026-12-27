from copy import deepcopy

from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot, QMetaObject, Qt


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
        # Emit from the model's thread so UI listeners update reliably.
        QMetaObject.invokeMethod(self, "_emit_changed", Qt.ConnectionType.QueuedConnection)

    @pyqtSlot()
    def _emit_changed(self):
        self.available_services_model_changed.emit()
