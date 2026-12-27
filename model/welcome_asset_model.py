from copy import deepcopy
from typing import List

from PyQt6.QtCore import pyqtSignal, QObject

from controller.data_transfer_objects.welcome_model import WelcomeAsset


class WelcomeAssetModel(QObject):
    welcome_asset_model_changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.__contents = []

    @property
    def contents(self) -> List[WelcomeAsset]:
        return deepcopy(self.__contents)

    @contents.setter
    def contents(self, value: List[WelcomeAsset]):
        self.__contents = value
        self.welcome_asset_model_changed.emit()
