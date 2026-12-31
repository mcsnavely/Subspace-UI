# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtCore, QtGui, QtWidgets


def open_web_link(url: QtCore.QUrl, parent: QtWidgets.QWidget) -> bool:
    if url.scheme() not in ("https", "http"):
        return False
    if not url.isValid() or not url.host() or not QtGui.QDesktopServices.openUrl(url):
        QtWidgets.QMessageBox.warning(parent, "Could not open link", "The web link could not be opened.")
    return True
