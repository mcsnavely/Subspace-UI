# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import logging

from PyQt6 import QtCore, QtGui, QtWidgets

from utils.byte_size import format_byte_size

logger = logging.getLogger(__name__)

RIBBON_METRICS = (
    ("connectedUsers", "Connected"), ("loggedInUsers", "Logged in"), ("totalMessages", "Messages"),
    ("totalChatRooms", "Chat rooms"), ("totalFiles", "Files"), ("uploadsToday", "Uploads"),
    ("downloadsToday", "Downloads"))
DRAG_THRESHOLD_PIXELS = 4


class StatusRibbon(QtWidgets.QWidget):
    """Movable always-on-top strip with live system stats, shown while the main window is minimized."""
    restore_requested = QtCore.pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent, QtCore.Qt.WindowType.Tool | QtCore.Qt.WindowType.FramelessWindowHint
                         | QtCore.Qt.WindowType.WindowStaysOnTopHint)
        self.setObjectName("status_ribbon")
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAutoFillBackground(True)
        self.__drag_offset = None
        self.__dragged = False
        self.last_position = None

        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(12, 6, 8, 6)
        layout.setSpacing(12)
        self.state_label = QtWidgets.QLabel("○ Not connected", self)
        self.state_label.setObjectName("ribbon_state")
        layout.addWidget(self.state_label)
        self.metric_labels = {}
        for key, title in RIBBON_METRICS:
            label = QtWidgets.QLabel(self)
            label.setObjectName("ribbon_" + key)
            label.setVisible(False)
            layout.addWidget(label)
            self.metric_labels[key] = (title, label)
        self.database_label = QtWidgets.QLabel(self)
        self.database_label.setObjectName("ribbon_database")
        self.database_label.setVisible(False)
        layout.addWidget(self.database_label)
        self.restore_button = QtWidgets.QToolButton(self)
        self.restore_button.setObjectName("ribbon_restore_button")
        self.restore_button.setText("⤢")
        self.restore_button.setToolTip("Restore SubSpace")
        self.restore_button.setAccessibleName("Restore SubSpace")
        self.restore_button.setAutoRaise(True)
        self.restore_button.clicked.connect(self.restore_requested)
        layout.addWidget(self.restore_button)

    def set_connected(self, connected: bool) -> None:
        self.state_label.setText("● Connected" if connected else "○ Not connected")

    def show_status(self, status: dict) -> None:
        for key, (title, label) in self.metric_labels.items():
            value = status.get(key)
            label.setVisible(value is not None)
            if value is not None:
                label.setText("{} {}".format(title, value))
        size = format_byte_size(status.get("databaseSizeBytes"))
        self.database_label.setVisible(bool(size))
        self.database_label.setText("DB {}".format(size) if size else "")
        self.adjustSize()

    def clear_status(self) -> None:
        self.show_status({})

    def show_ribbon(self) -> None:
        if self.last_position is None:
            screen = QtWidgets.QApplication.primaryScreen().availableGeometry()
            self.adjustSize()
            self.last_position = QtCore.QPoint(screen.center().x() - self.width() // 2, screen.top() + 24)
        self.move(self.last_position)
        self.show()
        self.raise_()
        logger.info("Showing the minimized status ribbon")

    def hide_ribbon(self) -> None:
        self.hide()

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.setBrush(self.palette().color(QtGui.QPalette.ColorRole.Window))
        painter.setPen(self.palette().color(QtGui.QPalette.ColorRole.Mid))
        painter.drawRoundedRect(QtCore.QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 10, 10)

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.MouseButton.LeftButton:
            self.__drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self.__dragged = False
            event.accept()

    def mouseMoveEvent(self, event):
        if self.__drag_offset is None:
            return
        target = event.globalPosition().toPoint() - self.__drag_offset
        if (target - self.pos()).manhattanLength() >= DRAG_THRESHOLD_PIXELS or self.__dragged:
            self.__dragged = True
            self.move(target)
            self.last_position = target
        event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == QtCore.Qt.MouseButton.LeftButton and self.__drag_offset is not None:
            self.__drag_offset = None
            event.accept()
            if not self.__dragged:
                self.restore_requested.emit()
