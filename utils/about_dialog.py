# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

"""Help > About menus and the About dialog shared by every SubSpace window and tool."""

import logging

from PyQt6 import QtCore, QtGui, QtWidgets

from utils.legal_notice import about_html, about_title

logger = logging.getLogger(__name__)

ABOUT_DIALOG_NAME = "about_dialog"
ABOUT_ACTION_NAME = "about_action"


def show_about(parent: QtWidgets.QWidget | None, app_name: str, version: str | None = None,
               description: str | None = None) -> QtWidgets.QMessageBox:
    """Opens the About dialog without blocking and returns it."""
    logger.info("Opening the About dialog for %s.", app_name)
    dialog = QtWidgets.QMessageBox(parent)
    dialog.setObjectName(ABOUT_DIALOG_NAME)
    dialog.setAttribute(QtCore.Qt.WidgetAttribute.WA_DeleteOnClose)
    dialog.setWindowTitle(about_title(app_name))
    dialog.setTextFormat(QtCore.Qt.TextFormat.RichText)
    dialog.setText(about_html(app_name, version, description))
    dialog.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextBrowserInteraction)
    dialog.setStandardButtons(QtWidgets.QMessageBox.StandardButton.Ok)
    icon = QtWidgets.QApplication.windowIcon()
    if not icon.isNull():
        dialog.setIconPixmap(icon.pixmap(64, 64))
    dialog.finished.connect(lambda _result: logger.info("Closed the About dialog for %s.", app_name))
    dialog.open()
    return dialog


def add_about_menu(window: QtWidgets.QWidget, app_name: str, version: str | None = None,
                   description: str | None = None) -> QtGui.QAction:
    """Adds Help > About to a main window's menu bar, or a menu bar at the top of another window's layout."""
    if isinstance(window, QtWidgets.QMainWindow):
        menu_bar = window.menuBar()
    else:
        if window.layout() is None:
            raise ValueError(f"{type(window).__name__} needs a layout before an About menu can be added.")
        menu_bar = QtWidgets.QMenuBar(window)
        window.layout().setMenuBar(menu_bar)
    help_menu = menu_bar.addMenu("&Help")
    help_menu.setObjectName("help_menu")
    action = help_menu.addAction(about_title(app_name))
    action.setObjectName(ABOUT_ACTION_NAME)
    # On macOS this moves the item into the application menu, where users expect About.
    action.setMenuRole(QtGui.QAction.MenuRole.AboutRole)
    action.triggered.connect(lambda: show_about(window, app_name, version, description))
    return action
