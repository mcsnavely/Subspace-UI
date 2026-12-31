# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtWidgets
from PyQt6.QtWidgets import QListWidgetItem


class ListItemMoverButton(QtWidgets.QPushButton):

    def __init__(self, parent, from_list, to_list):
        super().__init__(parent)
        self.__from_list = from_list
        self.__to_list = to_list
        self.__from_list.currentRowChanged.connect(self.from_selection_changed)

        self.setEnabled(False)
        self.clicked.connect(self.move_from_list_to_list)

    def move_from_list_to_list(self):
        item = self.__from_list.currentItem()
        if item is not None:
            new_item = QListWidgetItem()
            new_item.setText(item.text())
            self.__to_list.addItem(new_item)
            self.__from_list.takeItem(self.__from_list.row(item))

    def from_selection_changed(self):
        self.setEnabled(self.__from_list.currentItem() is not None)

