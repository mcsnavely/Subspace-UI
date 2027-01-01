# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import logging

from PyQt6 import QtCore, QtGui, QtWidgets

from view.custom_ui_components.admin.admin_main_ui import UiAdminWindow

logger = logging.getLogger(__name__)


class AdminHostWindow(QtWidgets.QMainWindow):
    """Settings-style administration window: a toolbar tab strip above the existing admin panes."""

    def __init__(self, admin_content: UiAdminWindow, parent=None):
        super().__init__(parent)
        self.setObjectName("admin_host_window")
        self.setWindowTitle("Manage System")
        self.admin_content = admin_content
        self.setCentralWidget(admin_content)
        self.resize(760, 680)

        tabs = admin_content.tab_widget
        tabs.tabBar().hide()
        self.toolbar = QtWidgets.QToolBar("Administration", self)
        self.toolbar.setObjectName("admin_toolbar")
        self.toolbar.setMovable(False)
        self.toolbar.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.addToolBar(QtCore.Qt.ToolBarArea.TopToolBarArea, self.toolbar)
        self.__actions = QtGui.QActionGroup(self)
        self.__actions.setExclusive(True)
        for index in range(tabs.count()):
            action = self.toolbar.addAction(tabs.tabText(index))
            action.setCheckable(True)
            action.triggered.connect(lambda _checked, page=index: tabs.setCurrentIndex(page))
            self.__actions.addAction(action)
        tabs.currentChanged.connect(self.__sync_toolbar)
        self.__sync_toolbar(tabs.currentIndex())

    @QtCore.pyqtSlot(int)
    def __sync_toolbar(self, index: int) -> None:
        actions = self.__actions.actions()
        if 0 <= index < len(actions):
            actions[index].setChecked(True)

    def closeEvent(self, event):
        logger.info("Closing the administration window")
        super().closeEvent(event)
