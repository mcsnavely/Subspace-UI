# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from html import escape
from pathlib import Path
import re
from typing import Callable

from PyQt6 import QtCore, QtGui, QtWidgets

from utils.about_dialog import add_about_menu
from utils.welcome_html_layout import NON_RENDERED_TAGS, TEXT_ONLY_TAGS, HtmlLayout, VOID_TAGS
from view.custom_ui_components.welcome.feed_editor import MAX_IMAGE_SIDE, encode_image
from view.custom_ui_components.welcome.web_links import open_web_link


ELEMENT_MIME = "application/x-subspace-html-element"
BLOCK_MIME = "application/x-subspace-html-block"
ITEM_ROLE = QtCore.Qt.ItemDataRole.UserRole
PATH_ROLE = ITEM_ROLE + 2
NodePath = tuple[int, ...]
STYLE_PROPERTIES = ("width", "height", "text-align", "color", "background-color", "font-size", "font-weight",
                    "margin", "padding", "border", "border-radius")


class ElementPalette(QtWidgets.QListWidget):
    def __init__(self):
        super().__init__()
        self.templates: dict[str, str] = {}
        self.setDragEnabled(True)
        self.setMaximumWidth(170)
        self.setAccessibleName("HTML elements")

    def set_templates(self, templates: dict[str, str]):
        if templates != self.templates:
            self.templates = templates
            self.clear()
            self.addItems(sorted(templates, key=str.casefold))
        self.setEnabled(bool(templates))

    def mimeData(self, items):
        mime = QtCore.QMimeData()
        if items:
            mime.setData(ELEMENT_MIME, items[0].text().encode())
        return mime


class BlockDelegate(QtWidgets.QStyledItemDelegate):
    @staticmethod
    def box(rect: QtCore.QRect, dimensions: tuple[str, str, str]) -> QtCore.QRect:
        width_css, _, alignment = dimensions
        available = max(1, rect.width() - 12)
        percent = re.fullmatch(r"(\d+)%", width_css)
        pixels = re.fullmatch(r"(\d+)px", width_css)
        width = available * int(percent[1]) // 100 if percent else int(pixels[1]) if pixels else available
        width = min(available, max(32, width))
        slack = available - width
        x = rect.x() + 6 + (slack // 2 if alignment == "center" else slack if alignment == "right" else 0)
        return QtCore.QRect(x, rect.y() + 4, width, max(1, rect.height() - 8))

    @staticmethod
    def grip(box: QtCore.QRect) -> QtCore.QRect:
        return QtCore.QRect(box.right() - 13, box.bottom() - 13, 14, 14)

    def sizeHint(self, option, index):
        _, height, _ = index.data(ITEM_ROLE)
        pixels = re.fullmatch(r"(\d+)px", height)
        if index.data() in NON_RENDERED_TAGS or index.data(ITEM_ROLE + 1) is None:
            return QtCore.QSize(120, option.fontMetrics.height() + 16)
        default_height = 160 if index.data() == "img" else 86
        return QtCore.QSize(120, min(320, max(56, int(pixels[1]) + 8 if pixels else default_height)))

    def paint(self, painter, option, index):
        box = self.box(option.rect, index.data(ITEM_ROLE))
        selected = bool(option.state & QtWidgets.QStyle.StateFlag.State_Selected)
        painter.save()
        painter.fillRect(box, option.palette.base())
        painter.setPen(option.palette.highlight().color() if selected else option.palette.mid().color())
        painter.drawRect(box.adjusted(0, 0, -1, -1))
        painter.setPen(option.palette.text().color())
        header_height = option.fontMetrics.height()
        painter.drawText(box.adjusted(5, 1, -5, 0), int(QtCore.Qt.AlignmentFlag.AlignTop),
                         f"<{index.data()}>")
        document = index.data(ITEM_ROLE + 1)
        if document is not None:
            area = box.adjusted(4, header_height + 2, -4, -10)
            painter.setClipRect(area)
            painter.translate(area.topLeft())
            if index.data() == "img":
                size = document.size()
                scale = min(1.0, area.width() / max(1.0, size.width()), area.height() / max(1.0, size.height()))
                painter.scale(scale, scale)
            else:
                document.setTextWidth(area.width())
            context = QtGui.QAbstractTextDocumentLayout.PaintContext()
            context.palette = option.palette
            document.documentLayout().draw(painter, context)
        painter.restore()
        if selected and index.data() not in NON_RENDERED_TAGS:
            painter.fillRect(self.grip(box), option.palette.highlight())


class HtmlCanvas(QtWidgets.QTreeWidget):
    insert_requested = QtCore.pyqtSignal(tuple, str)
    move_requested = QtCore.pyqtSignal(tuple, int)
    image_requested = QtCore.pyqtSignal(tuple, str)
    resize_requested = QtCore.pyqtSignal(tuple, int, int, int)

    def __init__(self):
        super().__init__()
        self.setAccessibleName("HTML layout")
        self.setHeaderHidden(True)
        self.setIndentation(22)
        self.header().setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.Stretch)
        self.setItemDelegate(BlockDelegate(self))
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDragDropMode(QtWidgets.QAbstractItemView.DragDropMode.DragDrop)
        self.setDropIndicatorShown(True)
        self.setDefaultDropAction(QtCore.Qt.DropAction.MoveAction)
        self.resize_origin = None
        self.rubber_band = QtWidgets.QRubberBand(QtWidgets.QRubberBand.Shape.Rectangle, self.viewport())
        self.drop_line = QtWidgets.QRubberBand(QtWidgets.QRubberBand.Shape.Line, self.viewport())

    def drawBranches(self, painter, rect, index):
        item = self.itemFromIndex(index)
        if item.childIndicatorPolicy() == QtWidgets.QTreeWidgetItem.ChildIndicatorPolicy.DontShowIndicator:
            return
        x, y = rect.right() - self.indentation() // 2, rect.center().y()
        points = ((x - 4, y - 2), (x, y + 2), (x + 4, y - 2)) if item.isExpanded() else (
            (x - 2, y - 4), (x + 2, y), (x - 2, y + 4))
        painter.save()
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.setPen(QtGui.QPen(self.palette().text().color(), 1.6))
        painter.drawPolyline(QtGui.QPolygon([QtCore.QPoint(*point) for point in points]))
        painter.restore()

    def startDrag(self, supported_actions):
        if not self.currentItem():
            return
        mime = QtCore.QMimeData()
        mime.setData(BLOCK_MIME, b"")
        drag = QtGui.QDrag(self)
        drag.setMimeData(mime)
        drag.exec(QtCore.Qt.DropAction.MoveAction)

    def dragEnterEvent(self, event):
        self.dragMoveEvent(event)

    def dragMoveEvent(self, event):
        mime = event.mimeData()
        internal = mime.hasFormat(BLOCK_MIME) and event.source() is self and self.currentItem() is not None
        path, x, y = self.drop_location(event.position().toPoint(), not internal)
        if ((internal and self.currentItem().data(0, PATH_ROLE)[:-1] == path[:-1])
                or mime.hasFormat(ELEMENT_MIME) or self.is_image_drop(mime)):
            self.drop_line.setGeometry(x, y, max(1, self.viewport().width() - x), 3)
            self.drop_line.show()
            event.acceptProposedAction()
        else:
            self.drop_line.hide()
            event.ignore()

    def dragLeaveEvent(self, event):
        self.drop_line.hide()
        super().dragLeaveEvent(event)

    @staticmethod
    def is_image_drop(mime: QtCore.QMimeData) -> bool:
        return mime.hasUrls() and len(mime.urls()) == 1 and mime.urls()[0].isLocalFile()

    def drop_location(self, point: QtCore.QPoint, allow_children: bool) -> tuple[NodePath, int, int]:
        item = self.itemAt(point)
        if item is None:
            last = self.topLevelItem(self.topLevelItemCount() - 1)
            while last is not None and last.isExpanded() and last.childCount():
                last = last.child(last.childCount() - 1)
            return (self.topLevelItemCount(),), self.indentation(), self.visualItemRect(last).bottom() + 1 if last else 0
        path = item.data(0, PATH_ROLE)
        rect = self.visualItemRect(item)
        if point.y() <= rect.center().y():
            return path, rect.x(), rect.top()
        if allow_children and item.isExpanded():
            return (*path, 0), rect.x() + self.indentation(), rect.bottom() + 1
        last = item
        while last.isExpanded() and last.childCount():
            last = last.child(last.childCount() - 1)
        return (*path[:-1], path[-1] + 1), rect.x(), self.visualItemRect(last).bottom() + 1

    def dropEvent(self, event):
        self.drop_line.hide()
        mime = event.mimeData()
        item = self.currentItem()
        internal = mime.hasFormat(BLOCK_MIME) and event.source() is self and item is not None
        path, _, _ = self.drop_location(event.position().toPoint(), not internal)
        if internal:
            origin = item.data(0, PATH_ROLE)
            if origin[:-1] != path[:-1]:
                event.ignore()
                return
            self.move_requested.emit(origin, path[-1])
        elif mime.hasFormat(ELEMENT_MIME):
            self.insert_requested.emit(path, bytes(mime.data(ELEMENT_MIME)).decode(errors="replace"))
        elif self.is_image_drop(mime):
            self.image_requested.emit(path, mime.urls()[0].toLocalFile())
        else:
            event.ignore()
            return
        event.acceptProposedAction()

    def mousePressEvent(self, event):
        point = event.position().toPoint()
        item = self.itemAt(point)
        if (item is not None and item is self.currentItem() and item.text(0) not in NON_RENDERED_TAGS
                and event.button() == QtCore.Qt.MouseButton.LeftButton):
            rect = self.visualItemRect(item)
            box = BlockDelegate.box(rect, item.data(0, ITEM_ROLE))
            if BlockDelegate.grip(box).contains(point):
                self.resize_origin = item.data(0, PATH_ROLE), point, box, rect.width()
                self.rubber_band.setGeometry(box)
                self.rubber_band.show()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.resize_origin is None:
            super().mouseMoveEvent(event)
            return
        _, origin, box, available = self.resize_origin
        delta = event.position().toPoint() - origin
        width = min(available - 12, max(32, box.width() + delta.x()))
        height = min(1200, max(32, box.height() + delta.y()))
        self.rubber_band.setGeometry(QtCore.QRect(box.topLeft(), QtCore.QSize(width, height)))

    def mouseReleaseEvent(self, event):
        if self.resize_origin is None:
            super().mouseReleaseEvent(event)
            return
        path, _, box, available = self.resize_origin
        self.resize_origin = None
        size = self.rubber_band.size()
        self.rubber_band.hide()
        if size != box.size():
            percent = round(100 * size.width() / max(1, available - 12))
            self.resize_requested.emit(path, min(100, max(5, percent)), size.width(), size.height())


class WelcomeHtmlEditor(QtWidgets.QDialog):
    def __init__(self, source: str, preview: QtWidgets.QTextBrowser,
                 render: Callable[[str], str], parent: QtWidgets.QWidget):
        super().__init__(parent)
        self.setWindowTitle("Welcome HTML Editor")
        self.setWindowModality(QtCore.Qt.WindowModality.ApplicationModal)
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_DeleteOnClose)
        self.resize(960, 680)
        self.expanded: set[NodePath] = set()
        self.levels: dict[NodePath, tuple[int, HtmlLayout]] = {}
        self.items: dict[NodePath, QtWidgets.QTreeWidgetItem] = {}
        self.design_source = source
        self.render = render
        self.preview = preview
        self.preview.setOpenLinks(False)
        self.preview.anchorClicked.connect(self.open_preview_link)
        self.source = QtWidgets.QPlainTextEdit(source)
        self.source.setAccessibleName("HTML source")
        self.source.setLineWrapMode(QtWidgets.QPlainTextEdit.LineWrapMode.NoWrap)
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.addTab(self.build_design(), "Design")
        self.tabs.addTab(self.source, "Source")
        self.tabs.addTab(preview, "Preview")
        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Cancel)
        self.apply_button = buttons.addButton("Apply HTML", QtWidgets.QDialogButtonBox.ButtonRole.AcceptRole)
        self.apply_button.setToolTip("Return HTML to Edit Welcome without saving to the server.")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self.status = QtWidgets.QLabel()
        self.status.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout = QtWidgets.QVBoxLayout(self)
        self.about_action = add_about_menu(self, "SubSpace Welcome HTML Editor",
                                           description="Visually designs the Welcome page HTML.")
        layout.addWidget(self.tabs)
        layout.addWidget(self.status)
        layout.addWidget(buttons)
        self.tabs.currentChanged.connect(self.tab_changed)
        self.refresh_design()

    def build_design(self) -> QtWidgets.QWidget:
        design = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(design)
        hint = QtWidgets.QLabel("Use the chevrons to show or hide child elements. Drag elements to add them or reorder "
                                "siblings. Select an element to edit it or drag its corner handle to resize.")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.layout_path = QtWidgets.QLabel()
        self.layout_path.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        layout.addWidget(self.layout_path)
        columns = QtWidgets.QHBoxLayout()
        self.palette = ElementPalette()
        self.palette.itemDoubleClicked.connect(self.append_element)
        columns.addWidget(self.palette)
        self.canvas = HtmlCanvas()
        self.canvas.insert_requested.connect(self.insert_element)
        self.canvas.image_requested.connect(self.insert_image)
        self.canvas.move_requested.connect(self.move_element)
        self.canvas.resize_requested.connect(self.resize_element)
        self.canvas.currentItemChanged.connect(lambda *_: self.refresh_properties())
        self.canvas.itemExpanded.connect(self.expand_item)
        self.canvas.itemCollapsed.connect(self.collapse_item)
        columns.addWidget(self.canvas, 1)
        properties_panel = QtWidgets.QVBoxLayout()
        self.properties = QtWidgets.QTableWidget(0, 2)
        self.properties.setAccessibleName("Element properties")
        self.properties.setHorizontalHeaderLabels(("Property", "Value"))
        self.properties.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeMode.ResizeToContents)
        self.properties.horizontalHeader().setStretchLastSection(True)
        self.properties.verticalHeader().hide()
        self.properties.cellChanged.connect(self.change_property)
        properties_panel.addWidget(self.properties)
        self.replace_button = QtWidgets.QPushButton("Replace image…")
        self.replace_button.clicked.connect(self.replace_image)
        properties_panel.addWidget(self.replace_button)
        order_buttons = QtWidgets.QHBoxLayout()
        for label, direction in (("Move up", -1), ("Move down", 1)):
            move = QtWidgets.QPushButton(label)
            move.clicked.connect(lambda checked=False, step=direction: self.move_selected(step))
            order_buttons.addWidget(move)
        properties_panel.addLayout(order_buttons)
        remove = QtWidgets.QPushButton("Remove element")
        remove.clicked.connect(self.remove_element)
        properties_panel.addWidget(remove)
        columns.addLayout(properties_panel)
        layout.addLayout(columns)
        return design

    def tab_changed(self, index: int):
        if index == 0 and self.source.toPlainText() != self.design_source:
            self.expanded.clear()
            self.refresh_design()
        elif index == 2:
            self.preview.setHtml(self.render(self.source.toPlainText()))

    def open_preview_link(self, url: QtCore.QUrl):
        if not open_web_link(url, self.preview) and not url.path() and url.hasFragment():
            self.preview.scrollToAnchor(url.fragment())

    def refresh_design(self, selection: NodePath = (), *, reload_properties: bool = True):
        self.design_source = self.source.toPlainText()
        root = HtmlLayout(self.design_source)
        self.canvas.setEnabled(root.can_edit)
        self.status.setText("" if root.can_edit else "The visual layout could not read this HTML. Edit it in Source.")
        scroll = self.canvas.verticalScrollBar().value()
        with QtCore.QSignalBlocker(self.canvas):
            self.canvas.clear()
            self.block_documents = []
            self.items.clear()
            self.levels.clear()
            self.add_level((), 0, root)
            self.canvas.setCurrentItem(self.items.get(selection))
            self.canvas.verticalScrollBar().setValue(scroll)
            if selection in self.items:
                self.canvas.scrollToItem(self.items[selection])
        if reload_properties:
            self.refresh_properties()

    def add_level(self, parent: NodePath, offset: int, layout: HtmlLayout):
        self.levels[parent] = offset, layout
        parent_item = self.items[parent] if parent else self.canvas.invisibleRootItem()
        for row, block in enumerate(layout.blocks):
            path = (*parent, row)
            item = QtWidgets.QTreeWidgetItem(parent_item, [block.tag])
            self.items[path] = item
            item.setData(0, PATH_ROLE, path)
            alignment = block.style("text-align") or block.attribute("align")
            item.setData(0, ITEM_ROLE, (block.dimension("width"), block.dimension("height"), alignment))
            empty_container = (block.tag not in VOID_TAGS and block.tag not in TEXT_ONLY_TAGS
                               and not layout.source[block.open_end:block.close_start].strip()
                               and not layout.source[block.start:block.open_end].endswith("/>"))
            expandable = block.has_children or empty_container
            policy = QtWidgets.QTreeWidgetItem.ChildIndicatorPolicy
            item.setChildIndicatorPolicy(policy.ShowIndicator if expandable else policy.DontShowIndicator)
            if block.tag not in NON_RENDERED_TAGS and not block.has_children:
                document = QtGui.QTextDocument()
                document.setResourceProvider(self.image_resource)
                document.setHtml(self.render(block.preview_fragment(layout.source, layout.parent_tag)))
                if block.tag == "img":
                    document.adjustSize()
                self.block_documents.append(document)
                item.setData(0, ITEM_ROLE + 1, document)
            if expandable and path in self.expanded:
                self.load_children(path)
                item.setExpanded(True)

    def load_children(self, path: NodePath):
        if path not in self.levels:
            offset, layout = self.levels[path[:-1]]
            block = layout.blocks[path[-1]]
            self.add_level(path, offset + block.open_end,
                           HtmlLayout(layout.source[block.open_end:block.close_start], block.tag))

    def expand_item(self, item: QtWidgets.QTreeWidgetItem):
        path = item.data(0, PATH_ROLE)
        self.expanded.add(path)
        with QtCore.QSignalBlocker(self.canvas):
            self.load_children(path)
        self.select_branch(item)

    def collapse_item(self, item: QtWidgets.QTreeWidgetItem):
        self.expanded.discard(item.data(0, PATH_ROLE))
        self.select_branch(item)

    def select_branch(self, item: QtWidgets.QTreeWidgetItem):
        if self.canvas.currentItem() is item:
            self.refresh_properties()
        else:
            self.canvas.setCurrentItem(item)

    def current_path(self) -> NodePath:
        item = self.canvas.currentItem()
        return item.data(0, PATH_ROLE) if item else ()

    def palette_parent(self, path: NodePath) -> NodePath:
        return path if path in self.expanded else path[:-1]

    def image_resource(self, url: QtCore.QUrl):
        return self.preview.document().resource(QtGui.QTextDocument.ResourceType.ImageResource, url)

    def apply_edit(self, parent: NodePath, source: str, selection: NodePath, *, reload_properties: bool = True,
                   order: list[int | None] | None = None):
        offset, layout = self.levels[parent]
        if source == layout.source:
            return
        if order is not None:
            self.reindex_expansion(parent, order)
        cursor = self.source.textCursor()
        cursor.beginEditBlock()
        # QTextCursor offsets count UTF-16 code units, unlike Python string offsets.
        start = len(self.design_source[:offset].encode("utf-16-le")) // 2
        length = len(layout.source.encode("utf-16-le")) // 2
        cursor.setPosition(start)
        cursor.setPosition(start + length, QtGui.QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(source)
        cursor.endEditBlock()
        self.refresh_design(selection, reload_properties=reload_properties)

    def reindex_expansion(self, parent: NodePath, order: list[int | None]):
        new_indexes = {old: new for new, old in enumerate(order) if old is not None}
        depth = len(parent)
        expanded = set()
        for path in self.expanded:
            if len(path) <= depth or path[:depth] != parent:
                expanded.add(path)
            elif path[depth] in new_indexes:
                expanded.add((*parent, new_indexes[path[depth]], *path[depth + 1:]))
        self.expanded = expanded

    def populate_properties(self, path: NodePath):
        with QtCore.QSignalBlocker(self.properties):
            self.properties.setRowCount(0)
            self.replace_button.setVisible(False)
            if not path:
                return
            _, layout = self.levels[path[:-1]]
            block = layout.blocks[path[-1]]
            values = [("ID", "id", block.attribute("id")), ("Class", "class", block.attribute("class")),
                      ("Title", "title", block.attribute("title"))]
            if block.tag in ("a", "area"):
                values.append(("Link URL", "href", block.attribute("href")))
            if block.tag == "a":
                values.extend((("Link target", "target", block.attribute("target")),
                               ("Link relationship", "rel", block.attribute("rel"))))
            if block.tag == "img":
                values.append(("Image source", "src", block.attribute("src")))
                values.append(("Alt text", "alt", block.attribute("alt")))
                self.replace_button.show()
            if block.tag not in VOID_TAGS:
                values.append(("Content (HTML)", "inner", layout.source[block.open_end:block.close_start]))
            shown = {"style", "data-subspace-size", *(key for _, key, _ in values)}
            values.extend((f"HTML {key}" if key in STYLE_PROPERTIES else key, key, value or "")
                          for key, value in block.attributes if key not in shown)
            values.append(("Inline CSS", "style", block.attribute("style")))
            values.extend((name, f"style:{name}", block.dimension(name) if name in ("width", "height") else block.style(name))
                          for name in STYLE_PROPERTIES)
            self.properties.setRowCount(len(values))
            for index, (label, key, value) in enumerate(values):
                name = QtWidgets.QTableWidgetItem(label)
                name.setFlags(name.flags() & ~QtCore.Qt.ItemFlag.ItemIsEditable)
                name.setData(ITEM_ROLE, key)
                self.properties.setItem(index, 0, name)
                self.properties.setItem(index, 1, QtWidgets.QTableWidgetItem(value))

    def change_property(self, index: int, column: int):
        path = self.current_path()
        if column != 1 or not path:
            return
        parent, row = path[:-1], path[-1]
        _, layout = self.levels[parent]
        block = layout.blocks[row]
        key = self.properties.item(index, 0).data(ITEM_ROLE)
        value = self.properties.item(index, 1).text()
        if key == "href" and value and not value.startswith("#"):
            url = QtCore.QUrl(value)
            if not url.isValid() or url.scheme() not in ("http", "https") or not url.host():
                with QtCore.QSignalBlocker(self.properties):
                    self.properties.item(index, column).setText(block.attribute("href"))
                self.status.setText("Enter a complete HTTP or HTTPS address, or a #fragment.")
                return
        if key == "inner":
            source = block.edit(layout.source, inner_html=value)
            if source != layout.source:
                self.expanded = {branch for branch in self.expanded
                                 if len(branch) <= len(path) or branch[:len(path)] != path}
        elif key.startswith("style:"):
            style = key[6:]
            marker = ({"data-subspace-size": "1"}
                      if style in ("width", "height") and block.tag not in NON_RENDERED_TAGS else None)
            source = block.edit(layout.source, attributes=marker, styles={style: value.strip()})
        else:
            source = block.edit(layout.source, attributes={key: value})
        self.apply_edit(parent, source, path, reload_properties=False)
        if key == "inner" or key == "style" or key.startswith("style:"):
            # Rebuilding cells during the table delegate's commit would delete its current item.
            QtCore.QMetaObject.invokeMethod(self, "refresh_properties", QtCore.Qt.ConnectionType.QueuedConnection)

    @QtCore.pyqtSlot()
    def refresh_properties(self):
        path = self.current_path()
        _, layout = self.levels[self.palette_parent(path)]
        self.palette.set_templates(layout.available_elements)
        self.layout_path.setText(" > ".join(["Page", *(f"<{self.items[path[:depth]].text(0)}>"
                                                       for depth in range(1, len(path) + 1))]))
        self.populate_properties(path)

    def move_element(self, path: NodePath, destination: int):
        parent, row = path[:-1], path[-1]
        _, layout = self.levels[parent]
        index = destination - (row < destination)
        order: list[int | None] = list(range(len(layout.blocks)))
        order.insert(index, order.pop(row))
        self.apply_edit(parent, layout.move(row, destination), (*parent, index), order=order)

    def move_selected(self, direction: int):
        path = self.current_path()
        if path:
            _, layout = self.levels[path[:-1]]
            row = path[-1]
            if 0 <= row + direction < len(layout.blocks):
                self.move_element(path, row - 1 if direction < 0 else row + 2)

    def resize_element(self, path: NodePath, percent: int, width: int, height: int):
        parent, row = path[:-1], path[-1]
        _, layout = self.levels[parent]
        block = layout.blocks[row]
        width_css = f"{width}px" if block.tag == "img" else f"{percent}%"
        self.apply_edit(parent, block.edit(layout.source, attributes={"data-subspace-size": "1"},
                                           styles={"width": width_css, "height": f"{height}px"}), path)

    def remove_element(self):
        path = self.current_path()
        if path:
            parent, row = path[:-1], path[-1]
            _, layout = self.levels[parent]
            block = layout.blocks[row]
            order = [index for index in range(len(layout.blocks)) if index != row]
            selection = (*parent, min(row, len(order) - 1)) if order else parent
            self.apply_edit(parent, layout.source[:block.start] + layout.source[block.end:], selection, order=order)

    def append_element(self, item: QtWidgets.QListWidgetItem):
        parent = self.palette_parent(self.current_path())
        self.insert_element((*parent, len(self.levels[parent][1].blocks)), item.text())

    def insert_markup(self, path: NodePath, markup: str):
        parent, row = path[:-1], path[-1]
        _, layout = self.levels[parent]
        order: list[int | None] = list(range(len(layout.blocks)))
        order.insert(row, None)
        self.apply_edit(parent, layout.insert(row, markup), path, order=order)

    def insert_element(self, path: NodePath, name: str):
        template = self.levels[path[:-1]][1].available_elements.get(name)
        if template is None:
            self.status.setText("This element cannot be added here. Open a content container or use Source.")
            return
        if name == "Image":
            self.insert_image(path, self.choose_image())
        else:
            self.insert_markup(path, template)

    def choose_image(self) -> str:
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Choose an image", "", "Images (*.png *.jpg *.jpeg *.webp *.bmp *.gif)")
        return path

    def inline_image(self, path: str) -> str | None:
        if not path:
            return None
        reader = QtGui.QImageReader(path)
        reader.setAutoTransform(True)
        size = reader.size()
        if size.isValid() and max(size.width(), size.height()) > MAX_IMAGE_SIDE:
            reader.setScaledSize(size.scaled(MAX_IMAGE_SIDE, MAX_IMAGE_SIDE, QtCore.Qt.AspectRatioMode.KeepAspectRatio))
        image = reader.read()
        if image.isNull():
            self.status.setText(f"Could not open image: {reader.errorString()}")
            return None
        try:
            return "data:image/png;base64," + encode_image(image)
        except ValueError as error:
            self.status.setText(str(error))
            return None

    def insert_image(self, target: NodePath, path: str):
        template = self.levels[target[:-1]][1].available_elements.get("Image")
        if template is None:
            self.status.setText("Images cannot be added here. Open a content container or use Source.")
            return
        source = self.inline_image(path)
        if source:
            self.insert_markup(target, template.format(source=source, alt=escape(Path(path).stem, quote=True)))

    def replace_image(self):
        path = self.current_path()
        if path:
            source = self.inline_image(self.choose_image())
            if source:
                _, layout = self.levels[path[:-1]]
                self.apply_edit(path[:-1], layout.blocks[path[-1]].edit(layout.source, attributes={"src": source}), path)
