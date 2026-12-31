# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtWidgets
from PyQt6.QtCore import pyqtSlot, Qt, QUrl
from PyQt6.QtGui import QImage, QTextDocument
from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget, QTextEdit, QLineEdit, QLabel, QTableWidget, \
    QTableWidgetItem, QAbstractItemView, QHeaderView

from controller.data_transfer_objects.welcome_model import FEED_CONTENT_TYPE, WelcomeAsset
from controller.services.session.session_factory import SessionFactory
from controller.welcome_controller import WelcomeController
from view.custom_ui_components.admin.welcome_html_editor import WelcomeHtmlEditor
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout
from view.custom_ui_components.welcome.feed_editor import FeedEditor
from view.custom_ui_components.welcome.web_links import open_web_link
from utils.byte_size import format_byte_size
from utils.welcome_html_layout import welcome_layout_html
from utils.welcome_placeholders import substitute_placeholders, placeholder_token, image_mime_type, image_bytes, \
    placeholder_insert_text, replace_image_sources

PREVIEW_IMAGE_SCHEME = "subspace-placeholder"


class PlaceholderPreview(QtWidgets.QTextBrowser):
    """Preview that renders image placeholders from decoded images cached once per placeholder refresh,
    instead of re-decoding large base64 data: URIs on every keystroke."""

    def __init__(self):
        super().__init__()
        self.setOpenLinks(False)
        self.image_values: dict[str, str] = {}
        self.__images: dict[str, QImage] = {}

    def set_image_values(self, image_values: dict[str, str]) -> None:
        self.image_values = image_values
        self.__images = {}

    def loadResource(self, resource_type: int, url: QUrl):
        if resource_type == QTextDocument.ResourceType.ImageResource and url.scheme() == PREVIEW_IMAGE_SCHEME:
            name = url.path()
            if name not in self.__images and name in self.image_values:
                self.__images[name] = QImage.fromData(image_bytes(self.image_values[name]))
            if name in self.__images:
                return self.__images[name]
        return super().loadResource(resource_type, url)


class WelcomeEditWindow(QWidget):

    def __init__(self, session_id: str, welcome_controller : WelcomeController):
        super().__init__(flags=Qt.WindowType.Dialog)
        self.resize(1048, 850)
        self.__session_id = session_id
        self.welcome_controller = welcome_controller
        self.assets: list[WelcomeAsset] = []
        self.selected_asset: WelcomeAsset | None = None
        self.is_add = False

        window_layout = QVBoxLayout(self)
        button_layout = ButtonFlowLayout()

        window_layout.addWidget(QLabel("Record Id"))
        welcome_selection_box = QtWidgets.QComboBox()
        welcome_selection_box.setMaximumWidth(150)
        window_layout.addWidget(welcome_selection_box)
        self.welcome_selection_box = welcome_selection_box
        welcome_selection_box.addItem("< New >")

        window_layout.addWidget(QLabel("Content Type"))
        welcome_content_type_selection_box = QtWidgets.QComboBox()
        welcome_content_type_selection_box.addItem("TextContent")
        welcome_content_type_selection_box.addItem("HTMLContent")
        welcome_content_type_selection_box.addItem("StyleSheetContent")
        welcome_content_type_selection_box.addItem("Feed")
        welcome_content_type_selection_box.setMaximumWidth(200)
        window_layout.addWidget(welcome_content_type_selection_box)
        self.welcome_content_type_selection_box = welcome_content_type_selection_box

        window_layout.addWidget(QLabel("Sequence Number"))
        sequence_field = QLineEdit()
        self.sequence_field = sequence_field
        sequence_field.setMaximumWidth(100)
        window_layout.addWidget(sequence_field)

        # content could be set as HTML vv
        window_layout.addWidget(QLabel("Preview"))
        self.welcome_content_preview = PlaceholderPreview()
        self.welcome_content_preview.anchorClicked.connect(self.open_preview_link)
        self.welcome_content_preview.setMinimumHeight(160)
        window_layout.addWidget(self.welcome_content_preview)
        self.welcome_content_preview.setReadOnly(True)

        # content could be set as HTML vv
        edit_layout = QHBoxLayout()
        edit_column = QVBoxLayout()
        edit_column.addWidget(QLabel("Edit"))
        self.welcome_content_edit = QTextEdit()
        self.welcome_content_edit.setMinimumHeight(160)
        edit_column.addWidget(self.welcome_content_edit)
        edit_layout.addLayout(edit_column, 1)

        placeholder_column = QVBoxLayout()
        placeholder_column.addWidget(QLabel("Available placeholders (double-click to insert)"))
        self.placeholder_table = QTableWidget(0, 2)
        self.placeholder_table.setHorizontalHeaderLabels(["Placeholder", "Value"])
        self.placeholder_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.placeholder_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.placeholder_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.placeholder_table.verticalHeader().setVisible(False)
        self.placeholder_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.placeholder_table.horizontalHeader().setStretchLastSection(True)
        self.placeholder_table.setMinimumWidth(320)
        self.placeholder_table.setToolTip("Use {{Name}} in welcome content; names come from the "
                                          "System Properties and Properties tabs.")
        placeholder_column.addWidget(self.placeholder_table)
        self.placeholder_status = QLabel("")
        self.placeholder_status.setWordWrap(True)
        self.placeholder_status.setMaximumWidth(320)
        placeholder_column.addWidget(self.placeholder_status)
        edit_layout.addLayout(placeholder_column)
        window_layout.addLayout(edit_layout)

        self.submit_button = QtWidgets.QPushButton()
        button_layout.addWidget(self.submit_button)
        self.submit_button.setText("Submit")

        self.clear_button = QtWidgets.QPushButton()
        button_layout.addWidget(self.clear_button)
        self.clear_button.setText("Clear")

        self.delete_button = QtWidgets.QPushButton()
        button_layout.addWidget(self.delete_button)
        self.delete_button.setText("Delete")

        self.feed_button = QtWidgets.QPushButton("Open Feed Editor")
        self.feed_button.hide()
        button_layout.addWidget(self.feed_button)
        self.html_button = QtWidgets.QPushButton("Open HTML Editor")
        self.html_button.hide()
        button_layout.addWidget(self.html_button)
        window_layout.addLayout(button_layout)
        self.save_status = QLabel()
        self.save_status.setTextFormat(Qt.TextFormat.PlainText)
        self.save_status.setWordWrap(True)
        window_layout.addWidget(self.save_status)

        welcome_content_type_selection_box.currentIndexChanged.connect(self.update_preview_window)
        welcome_selection_box.currentIndexChanged.connect(self.asset_selection_changed)
        self.welcome_content_edit.textChanged.connect(self.update_preview_window)
        self.submit_button.clicked.connect(self.submit_clicked)
        self.clear_button.clicked.connect(self.clear_clicked)
        self.delete_button.clicked.connect(self.delete_clicked)
        self.feed_button.clicked.connect(self.open_feed)
        self.html_button.clicked.connect(self.open_html_editor)
        welcome_controller.welcome_write_failed.connect(self.welcome_write_failed)
        self.placeholder_table.cellDoubleClicked.connect(self.insert_placeholder)
        session = SessionFactory.instance().get_session(session_id)
        # The editor works on raw templates so {{placeholders}} stay editable; the live welcome screen
        # keeps using the server-substituted welcome_asset_model.
        session.welcome_template_model.welcome_asset_model_changed.connect(self.populate_asset_selection_box)
        session.welcome_placeholder_model.welcome_placeholder_model_changed.connect(self.populate_placeholders)
        self.placeholders: dict[str, str] = {}
        self.populate_placeholders()
        self.welcome_controller.get_all_welcome_templates(self.__session_id)
        self.welcome_controller.get_welcome_placeholders(self.__session_id)

    @pyqtSlot()
    def update_preview_window(self) -> None:
        content = self.welcome_content_edit.toPlainText()
        self.welcome_content_preview.clear()
        is_feed = self.selected_content_type == FEED_CONTENT_TYPE
        self.welcome_content_edit.setEnabled(not is_feed)
        self.placeholder_table.setEnabled(not is_feed)
        self.clear_button.setEnabled(not is_feed)
        self.html_button.setVisible(self.is_html())
        self.feed_button.setVisible(is_feed and self.selected_asset is not None
                                    and self.selected_asset.content_type == FEED_CONTENT_TYPE)
        if is_feed:
            self.welcome_content_preview.setPlainText("Save the Feed resource, then open its editor to manage cards.")
            return
        if self.is_html():
            self.welcome_content_preview.setHtml(self.preview_html(content))
        else:
            self.welcome_content_preview.setPlainText(substitute_placeholders(content, self.placeholders))

    def is_html(self) -> bool:
        return self.welcome_content_type_selection_box.currentText() == "HTMLContent"

    def preview_html(self, content: str) -> str:
        sources = {name: f"{PREVIEW_IMAGE_SCHEME}:{name}" for name in self.welcome_content_preview.image_values}
        return welcome_layout_html(substitute_placeholders(replace_image_sources(content, sources), self.placeholders))

    def open_preview_link(self, url: QUrl):
        if not open_web_link(url, self.welcome_content_preview) and not url.path() and url.hasFragment():
            self.welcome_content_preview.scrollToAnchor(url.fragment())

    def open_html_editor(self):
        asset_id = self.selected_asset.id if self.selected_asset is not None else None
        preview = PlaceholderPreview()
        preview.set_image_values(self.welcome_content_preview.image_values)
        editor = WelcomeHtmlEditor(self.welcome_content_edit.toPlainText(), preview, self.preview_html, self)

        def apply_html():
            current_id = self.selected_asset.id if self.selected_asset is not None else None
            if not self.is_html() or current_id != asset_id:
                self.save_status.setText("The selected Welcome resource changed. The HTML was not applied.")
                return
            self.welcome_content_edit.setPlainText(editor.source.toPlainText())

        editor.accepted.connect(apply_html)
        editor.show()

    @property
    def selected_content_type(self) -> int:
        return self.welcome_content_type_selection_box.currentIndex() + 1

    @pyqtSlot(str, str)
    def welcome_write_failed(self, session_id: str, message: str) -> None:
        if session_id == self.__session_id:
            self.is_add = False
            self.save_status.setText(message)

    def open_feed(self):
        session = SessionFactory.instance().get_session(self.__session_id)
        editor = FeedEditor(session, self.welcome_controller, self.selected_asset.id, self)
        editor.show()

    @pyqtSlot()
    def populate_placeholders(self) -> None:
        model = SessionFactory.instance().get_session(self.__session_id).welcome_placeholder_model
        self.placeholders = model.contents
        image_types = {name: image_mime_type(value) for name, value in self.placeholders.items()}
        self.welcome_content_preview.set_image_values(
            {name: self.placeholders[name] for name, mime in image_types.items() if mime})
        if not model.loaded:
            self.placeholder_status.setText("Loading placeholders...")
        elif not model.available:
            self.placeholder_status.setText("The server did not return placeholders. "
                                            "SubSpace Server 0.25.0 or later is required.")
        elif not self.placeholders:
            self.placeholder_status.setText("No System Properties or Properties are defined.")
        else:
            self.placeholder_status.setText("")
        self.placeholder_table.setRowCount(0)
        for row, name in enumerate(sorted(self.placeholders)):
            self.placeholder_table.insertRow(row)
            token_item = QTableWidgetItem(placeholder_token(name))
            token_item.setData(Qt.ItemDataRole.UserRole, name)
            self.placeholder_table.setItem(row, 0, token_item)
            value = self.placeholders[name]
            mime = image_types[name]
            if mime:
                # Large base64 values are summarised rather than shown in full.
                size = format_byte_size(len(image_bytes(value)))
                value_item = QTableWidgetItem(f"[{mime.split('/')[1].upper()} image, {size}]")
                value_item.setToolTip("Double-click while Content Type is HTMLContent to insert an inline <img>.")
            else:
                value_item = QTableWidgetItem(value)
            self.placeholder_table.setItem(row, 1, value_item)
        self.update_preview_window()

    @pyqtSlot(int, int)
    def insert_placeholder(self, row: int, _column: int = 0) -> None:
        item = self.placeholder_table.item(row, 0)
        if item is None:
            return
        name = item.data(Qt.ItemDataRole.UserRole)
        self.welcome_content_edit.insertPlainText(
            placeholder_insert_text(name, self.placeholders.get(name), self.is_html()))
        self.welcome_content_edit.setFocus()

    @pyqtSlot()
    def populate_asset_selection_box(self) -> None:
        selected_id = self.selected_asset.id if self.selected_asset else None
        previous_ids = {asset.id for asset in self.assets}
        self.assets = SessionFactory.instance().get_session(self.__session_id).welcome_template_model.contents
        if self.is_add:
            selected_id = next((asset.id for asset in self.assets if asset.id not in previous_ids), selected_id)
            self.is_add = False
        self.welcome_selection_box.blockSignals(True)
        self.welcome_selection_box.clear()
        self.welcome_selection_box.addItem("< New >")
        for asset in self.assets:
            self.welcome_selection_box.addItem(asset.id)
        self.welcome_selection_box.setCurrentIndex(max(0, self.welcome_selection_box.findText(selected_id or "")))
        self.welcome_selection_box.blockSignals(False)
        self.asset_selection_changed()

    def asset_selection_changed(self) -> None:
        asset_id = self.welcome_selection_box.currentText()
        self.selected_asset = next((asset for asset in self.assets if asset.id == asset_id), None)
        feed_available = not any(asset.content_type == FEED_CONTENT_TYPE and asset.id != asset_id
                                 for asset in self.assets)
        self.welcome_content_type_selection_box.model().item(FEED_CONTENT_TYPE - 1).setEnabled(feed_available)
        if self.selected_asset is None:
            self.welcome_content_type_selection_box.setCurrentIndex(0)
            self.welcome_content_edit.clear()
        else:
            self.welcome_content_type_selection_box.setCurrentIndex(self.selected_asset.content_type - 1)
            self.sequence_field.setText(str(self.selected_asset.sequence))
            self.welcome_content_edit.setPlainText(self.selected_asset.content)
        self.delete_button.setEnabled(self.selected_asset is not None)
        self.update_preview_window()

    def submit_clicked(self) -> None:
        self.save_status.clear()
        sequence = self.sequence_field.text().strip()
        if not sequence.isascii() or not sequence.isdecimal() or not 1 <= int(sequence) <= 2147483647:
            self.save_status.setText("Enter a positive sequence number up to 2,147,483,647.")
            return
        content_type = self.selected_content_type
        if content_type == FEED_CONTENT_TYPE and not self.welcome_content_type_selection_box.model().item(
                FEED_CONTENT_TYPE - 1).isEnabled():
            self.save_status.setText("Only one Welcome feed is allowed.")
            return
        if (self.selected_asset and self.selected_asset.content_type == FEED_CONTENT_TYPE
                and content_type != FEED_CONTENT_TYPE and not self.confirm_feed_removal()):
            return
        content = "" if content_type == FEED_CONTENT_TYPE else self.welcome_content_edit.toPlainText()
        if self.selected_asset is None:
            self.is_add = True
            self.welcome_controller.insert_welcome_asset(self.__session_id, str(int(sequence)), str(content_type), content)
        else:
            self.welcome_controller.update_welcome_asset(self.__session_id, self.selected_asset.id,
                                                         str(int(sequence)), str(content_type), content)

    def clear_clicked(self) -> None:
        self.welcome_content_edit.clear()
        self.welcome_content_preview.clear()

    def delete_clicked(self) -> None:
        self.save_status.clear()
        if self.selected_asset is not None and (
                self.selected_asset.content_type != FEED_CONTENT_TYPE or self.confirm_feed_removal()):
            self.welcome_controller.delete_welcome_asset(self.__session_id, self.selected_asset.id)

    def confirm_feed_removal(self) -> bool:
        return QtWidgets.QMessageBox.question(
            self, "Remove Welcome Feed", "Remove this feed and all of its cards, images, comments, and reactions?"
        ) == QtWidgets.QMessageBox.StandardButton.Yes
