from copy import deepcopy
from typing import Optional

from PyQt6.QtCore import QObject, pyqtSignal


class UsersModel(QObject):
    user_model_changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.__contents = None

    @property
    def contents(self) -> Optional[list]:
        return deepcopy(self.__contents)

    @contents.setter
    def contents(self, value):
        self.__contents = value
        self.user_model_changed.emit()
