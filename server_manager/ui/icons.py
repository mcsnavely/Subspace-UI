# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

"""Monochrome template images, so macOS tints the menu-bar icon for light, dark and highlighted menu bars."""
from PyQt6 import QtCore, QtGui

from server_manager.service import ServerState


SIZE = 18
ACTIVE_STATES = (ServerState.STARTING, ServerState.RUNNING, ServerState.STOPPING)
PROBLEM_STATES = (ServerState.FAILED, ServerState.EXTERNAL)


def _path(*points):
    path = QtGui.QPainterPath(QtCore.QPointF(*points[0]))
    for point in points[1:]:
        path.lineTo(QtCore.QPointF(*point))
    path.closeSubpath()
    return path


def _rocket():
    """A fat cartoon rocket like the dashboard's: rounded body, pointed nose, two fins and a nozzle."""
    body = QtGui.QPainterPath(QtCore.QPointF(9, 0.6))
    body.cubicTo(13.6, 2.2, 14.0, 7.0, 12.8, 10.6)
    body.lineTo(5.2, 10.6)
    body.cubicTo(4.0, 7.0, 4.4, 2.2, 9, 0.6)
    body.closeSubpath()
    rocket = body.united(_path((5.0, 6.6), (1.6, 9.8), (1.6, 12.0), (5.6, 10.6)))
    rocket = rocket.united(_path((13.0, 6.6), (16.4, 9.8), (16.4, 12.0), (12.4, 10.6)))
    return rocket.united(_path((7.0, 10.4), (11.0, 10.4), (10.5, 11.8), (7.5, 11.8)))


def _flame(length):
    """Exhaust fire below the nozzle: a long centre tongue between two shorter ones."""
    top = 12.0

    def at(x, fraction):
        return QtCore.QPointF(x, top + length * fraction)

    flame = QtGui.QPainterPath(at(6.3, 0))
    flame.quadTo(at(6.0, 0.45), at(6.9, 0.62))
    flame.quadTo(at(7.5, 0.48), at(7.8, 0.42))
    flame.quadTo(at(8.1, 0.85), at(9.0, 1.0))
    flame.quadTo(at(9.9, 0.85), at(10.2, 0.42))
    flame.quadTo(at(10.5, 0.48), at(11.1, 0.62))
    flame.quadTo(at(12.0, 0.45), at(11.7, 0))
    flame.closeSubpath()
    return flame


def _render(state, scale):
    pixmap = QtGui.QPixmap(int(SIZE * scale), int(SIZE * scale))
    pixmap.setDevicePixelRatio(scale)
    pixmap.fill(QtCore.Qt.GlobalColor.transparent)
    painter = QtGui.QPainter(pixmap)
    painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    painter.setPen(QtCore.Qt.PenStyle.NoPen)
    painter.setBrush(QtCore.Qt.GlobalColor.black)
    painter.drawPath(_rocket())
    # Porthole and racing stripe are cut out of the solid silhouette, as in template icons.
    painter.setCompositionMode(QtGui.QPainter.CompositionMode.CompositionMode_Clear)
    painter.drawEllipse(QtCore.QPointF(9, 4.9), 1.9, 1.9)
    painter.drawRect(QtCore.QRectF(4.0, 7.9, 10.0, 0.9))
    painter.setCompositionMode(QtGui.QPainter.CompositionMode.CompositionMode_SourceOver)
    if state in ACTIVE_STATES:
        painter.drawPath(_flame(5.7 if state == ServerState.RUNNING else 3.2))
    if state in PROBLEM_STATES:
        painter.drawRoundedRect(QtCore.QRectF(15.6, 0.8, 1.6, 4.8), 0.8, 0.8)
        painter.drawEllipse(QtCore.QPointF(16.4, 7.3), 0.9, 0.9)
    painter.end()
    return pixmap


def status_icon(state):
    icon = QtGui.QIcon()
    for scale in (1, 2):
        icon.addPixmap(_render(state, scale))
    icon.setIsMask(True)
    return icon


STATUS_COLORS = {
    ServerState.RUNNING: "#34c759",
    ServerState.STARTING: "#ffcc00",
    ServerState.STOPPING: "#ffcc00",
    ServerState.STOPPED: "#8e8e93",
    ServerState.EXTERNAL: "#ff9500",
    ServerState.FAILED: "#ff3b30",
}


def status_dot(state, diameter=10):
    """Coloured indicator matching the system colours used for status in macOS settings panes."""
    scale = 2
    pixmap = QtGui.QPixmap(diameter * scale, diameter * scale)
    pixmap.setDevicePixelRatio(scale)
    pixmap.fill(QtCore.Qt.GlobalColor.transparent)
    painter = QtGui.QPainter(pixmap)
    painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    painter.setPen(QtCore.Qt.PenStyle.NoPen)
    painter.setBrush(QtGui.QColor(STATUS_COLORS.get(state, "#8e8e93")))
    painter.drawEllipse(QtCore.QRectF(0, 0, diameter, diameter))
    painter.end()
    return QtGui.QIcon(pixmap)
