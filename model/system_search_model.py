from copy import deepcopy

from PyQt6.QtCore import QObject, pyqtSignal


class SystemSearchModel(QObject):
    search_model_changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.is_final = True
        self.__contents = []

    @property
    def is_final_result_set(self) -> bool:
        return self.is_final

    @is_final_result_set.setter
    def is_final_result_set(self, value):
        self.is_final = value

    @property
    def contents(self) -> []:
        return deepcopy(self.__contents)

    @contents.setter
    def contents(self, value):
        self.__contents = value
        self.search_model_changed.emit()
