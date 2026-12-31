# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtCore, QtWidgets
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout


class CompactTabWidget(QtWidgets.QTabWidget):
    """Hidden pages do not prevent the active page from shrinking."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.currentChanged.connect(self.updateGeometry)

    def minimumSizeHint(self):
        size = super().minimumSizeHint()
        page = self.currentWidget()
        if page is not None:
            pages = [self.widget(index).minimumSizeHint().expandedTo(self.widget(index).minimumSize())
                     for index in range(self.count())]
            active = page.minimumSizeHint().expandedTo(page.minimumSize())
            size.setWidth(size.width() - max(item.width() for item in pages) + active.width())
            size.setHeight(size.height() - max(item.height() for item in pages) + active.height())
        return size


class CompactLayout(QtCore.QObject):
    """Keep width-dependent action rows inside a compact, non-scrolling page."""

    minimum_size_changed = QtCore.pyqtSignal()

    def __init__(self, page, minimum=None):
        super().__init__(page)
        self.page = page
        self.minimum = minimum or QtCore.QSize(0, 0)
        self.timer = QtCore.QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.update_minimum)
        page.installEventFilter(self)

    def eventFilter(self, watched, event):
        if event.type() in (QtCore.QEvent.Type.Resize, QtCore.QEvent.Type.LayoutRequest, QtCore.QEvent.Type.Show):
            self.timer.start(0)
        return False

    def update_minimum(self):
        layout = self.page.layout()
        for label in self.page.findChildren(QtWidgets.QLabel):
            if self.page.isVisible() and label.parentWidget() is self.page and label.wordWrap():
                natural = QtWidgets.QLabel(label.text())
                natural.setFont(label.font())
                natural.setTextFormat(label.textFormat())
                natural.setWordWrap(True)
                natural.setMargin(label.margin())
                natural.setIndent(label.indent())
                label.setMinimumHeight(max(0, natural.heightForWidth(label.width())))
        for actions in self.page.findChildren(ButtonFlowLayout):
            if self.page.isVisible() and actions.parentWidget() is self.page:
                width = actions.geometry().width() or self.page.width()
                height = actions.heightForWidth(width)
                if actions.property("compactHeight") != height:
                    actions.setProperty("compactHeight", height)
                    actions.invalidate()
        minimum = layout.minimumSize().expandedTo(self.page.minimumSizeHint()).expandedTo(self.minimum)
        if self.page.minimumSize() != minimum:
            self.page.setMinimumSize(minimum)
            self.page.updateGeometry()
        self.minimum_size_changed.emit()


def _inside_content_viewport(widget, page):
    parent = widget.parentWidget()
    while parent is not None and parent is not page:
        if isinstance(parent, QtWidgets.QAbstractScrollArea):
            return True
        parent = parent.parentWidget()
    return False


def compact_layout(page):
    for layout in page.findChildren(QtWidgets.QLayout):
        if _inside_content_viewport(layout.parentWidget(), page):
            continue
        margins = layout.contentsMargins()
        layout.setContentsMargins(*(min(4, value) for value in (
            margins.left(), margins.top(), margins.right(), margins.bottom())))
        layout.setSpacing(2)
        if isinstance(layout, QtWidgets.QFormLayout):
            layout.setFieldGrowthPolicy(QtWidgets.QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)

    for widget in page.findChildren(QtWidgets.QWidget):
        if _inside_content_viewport(widget, page):
            continue
        if isinstance(widget, (QtWidgets.QTextEdit, QtWidgets.QPlainTextEdit)):
            maximum = widget.maximumHeight()
            widget.setMinimumSize(32, widget.fontMetrics().lineSpacing() + 2 * widget.frameWidth() + 8)
            widget.setMaximumHeight(maximum)
            widget.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Expanding)
        elif isinstance(widget, QtWidgets.QAbstractItemView) and not isinstance(widget, QtWidgets.QHeaderView):
            height = widget.fontMetrics().height() + 4 + 2 * widget.frameWidth()
            if isinstance(widget, QtWidgets.QTableView):
                height += widget.horizontalHeader().sizeHint().height()
            height += widget.horizontalScrollBar().sizeHint().height()
            widget.setMinimumSize(64, height)
            widget.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Expanding)
        elif isinstance(widget, (QtWidgets.QLineEdit, QtWidgets.QComboBox)):
            widget.setMinimumWidth(32)
            widget.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Fixed)

    containers = [page] + [widget for widget in page.findChildren(QtWidgets.QWidget)
                           if widget.layout() is not None
                           and not _inside_content_viewport(widget, page)
                           and not isinstance(widget, QtWidgets.QAbstractScrollArea)]
    for container in reversed(containers):
        contain_layout(container)


def contain_layout(page, minimum=None):
    if not hasattr(page, "_compact_layout"):
        page._compact_layout = CompactLayout(page, minimum)
    page._compact_layout.update_minimum()
