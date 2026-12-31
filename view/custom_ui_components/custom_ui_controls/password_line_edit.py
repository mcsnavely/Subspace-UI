# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtCore, QtGui, QtWidgets


class PasswordLineEdit(QtWidgets.QLineEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
        self.visibility_action = self.addAction(
            self._eye_icon(), QtWidgets.QLineEdit.ActionPosition.TrailingPosition)
        self.visibility_action.setText("Show password")
        self.visibility_action.setCheckable(True)
        self.visibility_action.toggled.connect(self._set_password_visible)

    def showEvent(self, event):
        self.visibility_action.setChecked(False)
        self.visibility_action.setIcon(self._eye_icon())
        super().showEvent(event)

    def _set_password_visible(self, visible):
        self.setEchoMode(QtWidgets.QLineEdit.EchoMode.Normal if visible else QtWidgets.QLineEdit.EchoMode.Password)
        self.visibility_action.setText("Hide password" if visible else "Show password")

    def _eye_icon(self):
        pixmap = QtGui.QPixmap(16, 16)
        pixmap.fill(QtCore.Qt.GlobalColor.transparent)
        painter = QtGui.QPainter(pixmap)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.setPen(QtGui.QPen(self.palette().color(QtGui.QPalette.ColorRole.Text), 1.5))
        outline = QtGui.QPainterPath()
        outline.moveTo(1, 8)
        outline.quadTo(8, 0, 15, 8)
        outline.quadTo(8, 16, 1, 8)
        painter.drawPath(outline)
        painter.drawEllipse(QtCore.QPointF(8, 8), 2, 2)
        painter.end()
        return QtGui.QIcon(pixmap)
