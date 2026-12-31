# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6.QtCore import Qt, QPointF, QRectF
from PyQt6.QtGui import QPainter, QColor, QPolygonF, QPen, QBrush
from PyQt6.QtWidgets import QWidget


class RocketIllustrationWidget(QWidget):
    """A hand-drawn (vector) retro rocket illustration, rendered with QPainter."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(55, 80)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.scale(self.width() / 220, self.height() / 320)

        cx = 110

        # exhaust flame
        flame = QPolygonF([
            QPointF(cx - 22, 230), QPointF(cx, 300), QPointF(cx + 22, 230),
        ])
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor("#ffb703")))
        painter.drawPolygon(flame)
        inner_flame = QPolygonF([
            QPointF(cx - 10, 230), QPointF(cx, 275), QPointF(cx + 10, 230),
        ])
        painter.setBrush(QBrush(QColor("#fb8500")))
        painter.drawPolygon(inner_flame)

        # fins (four total, drawn as a mirrored left/right pair)
        painter.setPen(QPen(QColor("#6a040f"), 2))
        painter.setBrush(QBrush(QColor("#d00000")))
        left_fin = QPolygonF([
            QPointF(cx - 40, 175), QPointF(cx - 85, 235), QPointF(cx - 40, 220),
        ])
        right_fin = QPolygonF([
            QPointF(cx + 40, 175), QPointF(cx + 85, 235), QPointF(cx + 40, 220),
        ])
        painter.drawPolygon(left_fin)
        painter.drawPolygon(right_fin)

        # body
        painter.setPen(QPen(QColor("#495057"), 2))
        painter.setBrush(QBrush(QColor("#ced4da")))
        body_rect = QRectF(cx - 40, 60, 80, 165)
        painter.drawRoundedRect(body_rect, 35, 35)

        # nose cone
        painter.setPen(QPen(QColor("#6a040f"), 2))
        painter.setBrush(QBrush(QColor("#d00000")))
        nose = QPolygonF([
            QPointF(cx, 20), QPointF(cx - 40, 95), QPointF(cx + 40, 95),
        ])
        painter.drawPolygon(nose)

        # antenna
        painter.setPen(QPen(QColor("#495057"), 3))
        painter.drawLine(QPointF(cx, 20), QPointF(cx, 4))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor("#495057")))
        painter.drawEllipse(QPointF(cx, 4), 4, 4)

        # racing stripe
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor("#d00000")))
        painter.drawRect(QRectF(cx - 40, 150, 80, 14))

        # portholes
        for y in (95, 190):
            painter.setPen(QPen(QColor("#495057"), 3))
            painter.setBrush(QBrush(QColor("#8ecae6")))
            painter.drawEllipse(QPointF(cx, y), 16, 16)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor("#ffffff")))
            painter.drawEllipse(QPointF(cx - 5, y - 5), 4, 4)

        painter.end()
