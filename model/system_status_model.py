from copy import deepcopy

from PyQt6.QtCore import QMetaObject, QObject, Qt, pyqtSignal, pyqtSlot


class SystemStatusModel(QObject):
    system_status_model_changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.__contents = {}

    @property
    def contents(self):
        return deepcopy(self.__contents)

    @contents.setter
    def contents(self, value):
        self.__contents = value
        QMetaObject.invokeMethod(self, "_emit_changed", Qt.ConnectionType.QueuedConnection)

    @pyqtSlot()
    def _emit_changed(self):
        self.system_status_model_changed.emit()