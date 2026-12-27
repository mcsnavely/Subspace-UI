from PyQt6 import QtWidgets
from PyQt6.QtCore import pyqtSlot, Qt, QUrl
from PyQt6.QtGui import QImage, QTextDocument
from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget, QTextEdit, QLineEdit, QLabel, QTableWidget, \
    QTableWidgetItem, QAbstractItemView, QHeaderView

from controller.data_transfer_objects.welcome_model import WelcomeAsset
from controller.services.session.session_factory import SessionFactory
from controller.welcome_controller import WelcomeController
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout
from utils.byte_size import format_byte_size
from utils.welcome_placeholders import substitute_placeholders, placeholder_token, image_mime_type, image_bytes, \
    placeholder_insert_text, replace_image_sources

PREVIEW_IMAGE_SCHEME = "subspace-placeholder"


class PlaceholderPreview(QTextEdit):
    """Preview that renders image placeholders from decoded images cached once per placeholder refresh,
    instead of re-decoding large base64 data: URIs on every keystroke."""

    def __init__(self):
        super().__init__()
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
        super().__init__()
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
        self.welcome_content_preview.setMinimumSize(1024, 350)
        window_layout.addWidget(self.welcome_content_preview)
        self.welcome_content_preview.setReadOnly(True)

        # content could be set as HTML vv
        edit_layout = QHBoxLayout()
        edit_column = QVBoxLayout()
        edit_column.addWidget(QLabel("Edit"))
        self.welcome_content_edit = QTextEdit()
        self.welcome_content_edit.setMinimumSize(700, 350)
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

        window_layout.addLayout(button_layout)

        welcome_content_type_selection_box.currentIndexChanged.connect(self.update_preview_window)
        welcome_selection_box.currentIndexChanged.connect(self.asset_selection_changed)
        self.welcome_content_edit.textChanged.connect(self.update_preview_window)
        self.submit_button.clicked.connect(self.submit_clicked)
        self.clear_button.clicked.connect(self.clear_clicked)
        self.delete_button.clicked.connect(self.delete_clicked)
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
        if self.is_html():
            sources = {name: f"{PREVIEW_IMAGE_SCHEME}:{name}" for name in self.welcome_content_preview.image_values}
            content = substitute_placeholders(replace_image_sources(content, sources), self.placeholders)
            self.welcome_content_preview.setHtml(content)
        else:
            self.welcome_content_preview.setPlainText(substitute_placeholders(content, self.placeholders))

    def is_html(self) -> bool:
        return self.welcome_content_type_selection_box.currentText() == "HTMLContent"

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
        current_selected_index = self.welcome_selection_box.currentIndex()
        self.welcome_selection_box.clear()
        self.assets = SessionFactory.instance().get_session(self.__session_id).welcome_template_model.contents
        self.welcome_selection_box.addItem("< New >")
        for asset in self.assets:
            self.welcome_selection_box.addItem(asset.id)
        if self.is_add:
            self.is_add = False
            self.welcome_selection_box.setCurrentIndex(self.welcome_selection_box.count() - 1)
        else:
            if current_selected_index >= self.welcome_selection_box.count():
                current_selected_index = self.welcome_selection_box.count() - 1
            self.welcome_selection_box.setCurrentIndex(current_selected_index)

    def asset_selection_changed(self) -> None:
        selected_index = self.welcome_selection_box.currentIndex()
        if selected_index < 0:
            self.welcome_selection_box.setCurrentIndex(self.welcome_selection_box.count() - 1)
            return
        if "< New >" == self.welcome_selection_box.currentText() and self.welcome_content_type_selection_box is not None:
            self.welcome_content_type_selection_box.setCurrentIndex(0)
            self.welcome_content_edit.clear()
            return
        asset_id = int(self.welcome_selection_box.itemText(selected_index))
        for asset in self.assets:
            if asset.id == str(asset_id):
                self.selected_asset = asset
                self.welcome_content_type_selection_box.setCurrentIndex(int(self.selected_asset.content_type) - 1)
                self.sequence_field.setText(str(self.selected_asset.sequence))
                self.welcome_content_edit.setPlainText(self.selected_asset.content)
                self.update_preview_window()
                break

    def submit_clicked(self) -> None:
        if "< New >" == self.welcome_selection_box.currentText():
            self.is_add = True
            self.welcome_controller.insert_welcome_asset(self.__session_id, self.sequence_field.text(),
                str(self.welcome_content_type_selection_box.currentIndex()+1),
                self.welcome_content_edit.toPlainText())
        else:
            self.welcome_controller.update_welcome_asset(self.__session_id, self.selected_asset.id,
                                                         self.sequence_field.text(),
                                                         str(self.welcome_content_type_selection_box.currentIndex()+1),
                                                         self.welcome_content_edit.toPlainText())

    def clear_clicked(self) -> None:
        self.welcome_content_edit.clear()
        self.welcome_content_preview.clear()

    def delete_clicked(self) -> None:
        if self.selected_asset is not None:
            self.welcome_controller.delete_welcome_asset(self.__session_id, self.selected_asset.id)
