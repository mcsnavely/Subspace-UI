# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from math import ceil

from PyQt6.QtCore import QRectF, QSize, Qt
from PyQt6.QtGui import (
    QAbstractTextDocumentLayout, QColor, QPainter, QPalette, QTextDocument, QTextOption,
)
from PyQt6.QtWidgets import QListWidget, QStyledItemDelegate


class ChatMessageDelegate(QStyledItemDelegate):
    CAPTION_ROLE = Qt.ItemDataRole.UserRole + 1
    BODY_ROLE = Qt.ItemDataRole.UserRole + 2
    GUTTER = 9
    PADDING_X = 10
    PADDING_Y = 5
    CAPTION_GAP = 2
    ROW_GAP = 4

    def __init__(self, view: QListWidget):
        super().__init__(view)
        self._view = view

    def sizeHint(self, option, index):
        width = self._view.viewport().width()
        document = self._body_document(option, index, width)
        height = self._row_height(option.fontMetrics.height(), ceil(document.size().height()))
        return QSize(width, height)

    def single_line_height(self):
        metrics = self._view.fontMetrics()
        return self._row_height(metrics.height(), metrics.lineSpacing())

    def _row_height(self, caption_height, body_height):
        return caption_height + self.CAPTION_GAP + body_height + 2 * self.PADDING_Y + self.ROW_GAP

    def paint(self, painter, option, index):
        row = option.rect
        outgoing = bool(index.data(Qt.ItemDataRole.TextAlignmentRole) & Qt.AlignmentFlag.AlignRight)
        palette = self._view.palette()
        document = self._body_document(option, index, row.width())
        text_width = min(document.textWidth(), ceil(document.idealWidth()))
        document.setTextWidth(text_width)
        width = text_width + 2 * self.PADDING_X
        x = row.x() + self.GUTTER if not outgoing else row.x() + row.width() - self.GUTTER - width
        caption_height = option.fontMetrics.height()
        bubble = QRectF(x, row.y() + caption_height + self.CAPTION_GAP,
                        width, ceil(document.size().height()) + 2 * self.PADDING_Y)

        painter.save()
        painter.setClipRect(row, Qt.ClipOperation.IntersectClip)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._bubble_color(palette, index, outgoing))
        painter.drawRoundedRect(bubble, 12, 12)

        caption_rect = QRectF(row.x() + self.GUTTER, row.y(), row.width() - 2 * self.GUTTER, caption_height)
        caption = option.fontMetrics.elidedText(index.data(self.CAPTION_ROLE), Qt.TextElideMode.ElideRight,
                                                max(0, int(caption_rect.width())))
        painter.setFont(option.font)
        painter.setPen(palette.color(QPalette.ColorRole.Text))
        alignment = Qt.AlignmentFlag.AlignRight if outgoing else Qt.AlignmentFlag.AlignLeft
        painter.drawText(caption_rect, int(alignment | Qt.AlignmentFlag.AlignVCenter), caption)

        painter.translate(bubble.x() + self.PADDING_X, bubble.y() + self.PADDING_Y)
        context = QAbstractTextDocumentLayout.PaintContext()
        context.palette = palette
        document.documentLayout().draw(painter, context)
        painter.restore()

    def _body_document(self, option, index, row_width):
        document = QTextDocument()
        document.setDefaultFont(option.font)
        document.setDocumentMargin(0)
        text_option = document.defaultTextOption()
        text_option.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        document.setDefaultTextOption(text_option)
        document.setPlainText(index.data(self.BODY_ROLE))
        # Leave space on the opposite side even when a message wraps at the full bubble width.
        bubble_width = min(row_width - 2 * self.GUTTER, int(row_width * 0.82), 460)
        document.setTextWidth(max(1, bubble_width - 2 * self.PADDING_X))
        return document

    @staticmethod
    def _bubble_color(palette, index, outgoing):
        base = palette.color(QPalette.ColorRole.Base)
        accent = palette.color(QPalette.ColorRole.Highlight) if outgoing else index.data(Qt.ItemDataRole.ForegroundRole).color()
        tint = 0.26 if outgoing else 0.18
        return QColor.fromRgbF(
            base.redF() * (1 - tint) + accent.redF() * tint,
            base.greenF() * (1 - tint) + accent.greenF() * tint,
            base.blueF() * (1 - tint) + accent.blueF() * tint,
        )
