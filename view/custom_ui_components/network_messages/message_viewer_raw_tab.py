# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtWidgets
from PyQt6.QtWidgets import QPlainTextEdit


class RawViewTab(QtWidgets.QWidget):

    def __init__(self, tab_widget):
        super().__init__()
        self.is_accepting_user_input = False
        self.setObjectName("raw_tab")

        plugins_table_widget = QtWidgets.QTableWidget(self)
        self.plugins_table_widget = plugins_table_widget
        plugins_table_widget.setSortingEnabled(True)

        self.text_area = QPlainTextEdit(self)
        self.text_area.setMinimumSize(900, 700)
        self.text_area.setMaximumSize(900, 700)

        tab_widget.addTab(self, "Raw Message")


