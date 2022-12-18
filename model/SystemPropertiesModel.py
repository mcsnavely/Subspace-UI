from copy import deepcopy

from PyQt5.QtCore import QObject, pyqtSignal

from controller.data_transfer_objects.system_properties import SystemProperties


class SystemPropertiesModel(QObject):
    system_properties_model_changed = pyqtSignal(object)

    def __init__(self):
        super().__init__()
        self.__contents = None

    @property
    def contents(self) -> SystemProperties:
        return deepcopy(self.__contents)

    @contents.setter
    def contents(self, value):
        self.__contents = value
        self.system_properties_model_changed.emit(None)
