# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtCore, QtWidgets


class ButtonFlowLayout(QtWidgets.QLayout):
    """Keep actions natural-sized on one row and equal-width when they wrap, within size limits."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._items = []
        self.setContentsMargins(0, 0, 0, 0)
        self.setSpacing(6)

    def addItem(self, item):
        widget = item.widget()
        if isinstance(widget, QtWidgets.QAbstractButton):
            widget.setSizePolicy(QtWidgets.QSizePolicy.Policy.Maximum, QtWidgets.QSizePolicy.Policy.Fixed)
        self._items.append(item)
        self.invalidate()

    def count(self):
        return len(self._items)

    def itemAt(self, index):
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index):
        if 0 <= index < len(self._items):
            item = self._items.pop(index)
            self.invalidate()
            return item
        return None

    def expandingDirections(self):
        return QtCore.Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._arrange(QtCore.QRect(0, 0, width, 0), False)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._arrange(rect, True)

    def minimumSize(self):
        size = QtCore.QSize(0, 0)
        for item in self._items:
            if not item.isEmpty():
                size = size.expandedTo(self._item_size_hint(item))
        margins = self.contentsMargins()
        size += QtCore.QSize(margins.left() + margins.right(),
                             margins.top() + margins.bottom())
        if self.property("compactHeight") is not None:
            size.setHeight(max(size.height(), self.property("compactHeight")))
        return size

    def sizeHint(self):
        return self.minimumSize()

    def _arrange(self, rect, apply):
        margins = self.contentsMargins()
        area = rect.adjusted(margins.left(), margins.top(), -margins.right(), -margins.bottom())
        x, y, row_height = area.x(), area.y(), 0
        spacing = max(0, self.spacing())
        items = [item for item in self._items if not item.isEmpty()]
        sizes = [QtCore.QSize(self._item_size_hint(item)) for item in items]
        button_widths = [
            size.width() for item, size in zip(items, sizes)
            if isinstance(item.widget(), QtWidgets.QAbstractButton)
        ]
        uniform_button_width = max(button_widths, default=0)
        wraps = self._has_wrapped_rows(sizes, area, spacing)

        for item, size in zip(items, sizes):
            widget = item.widget()
            if wraps and isinstance(widget, QtWidgets.QAbstractButton):
                size.setWidth(min(uniform_button_width, widget.maximumWidth()))
            if x > area.x() and x + size.width() > area.x() + area.width():
                x = area.x()
                y += row_height + spacing
                row_height = 0
            if apply:
                position = QtCore.QRect(QtCore.QPoint(x, y), size)
                geometry = QtWidgets.QStyle.visualRect(
                    self.parentWidget().layoutDirection() if self.parentWidget() else QtCore.Qt.LayoutDirection.LeftToRight,
                    area, position)
                if widget is None:
                    item.setGeometry(geometry)
                else:
                    widget.setGeometry(geometry)
            x += size.width() + spacing
            row_height = max(row_height, size.height())
        return y + row_height - rect.y() + margins.bottom()

    @staticmethod
    def _has_wrapped_rows(sizes, area, spacing):
        x = area.x()
        for size in sizes:
            if x > area.x() and x + size.width() > area.x() + area.width():
                return True
            x += size.width() + spacing
        return False

    @staticmethod
    def _item_size_hint(item):
        widget = item.widget()
        if widget is None:
            return item.sizeHint()
        return widget.sizeHint().expandedTo(widget.minimumSize()).boundedTo(widget.maximumSize())
