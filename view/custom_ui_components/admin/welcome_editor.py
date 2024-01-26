from PyQt5 import QtWidgets
from PyQt5.QtCore import pyqtSlot
from PyQt5.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget, QTextEdit, QLineEdit, QLabel

from controller.data_transfer_objects.welcome_model import WelcomeAsset
from controller.welcome_controller import WelcomeController


class WelcomeEditWindow(QWidget):

    def __init__(self, welcome_controller : WelcomeController):
        super().__init__()
        self.welcome_controller = welcome_controller
        self.assets: list[WelcomeAsset] = []
        self.selected_asset: WelcomeAsset | None = None

        window_layout = QVBoxLayout(self)
        button_layout = QHBoxLayout()

        window_layout.addWidget(QLabel("Record Id"))
        welcome_selection_box = QtWidgets.QComboBox()
        welcome_selection_box.setMaximumWidth(600)
        window_layout.addWidget(welcome_selection_box)
        self.welcome_selection_box = welcome_selection_box
        welcome_selection_box.currentIndexChanged.connect(self.asset_selection_changed)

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
        self.welcome_content_preview = QTextEdit()
        self.welcome_content_preview.setMinimumSize(1024, 350)
        window_layout.addWidget(self.welcome_content_preview)
        self.welcome_content_preview.setReadOnly(True)

        # content could be set as HTML vv
        window_layout.addWidget(QLabel("Edit"))
        self.welcome_content_edit = QTextEdit()
        self.welcome_content_edit.setMinimumSize(1024, 350)
        window_layout.addWidget(self.welcome_content_edit)

        self.submit_button = QtWidgets.QPushButton()
        button_layout.addWidget(self.submit_button)
        self.submit_button.setText("Submit")
        self.submit_button.clicked.connect(self.submit_clicked)

        self.clear_button = QtWidgets.QPushButton()
        button_layout.addWidget(self.clear_button)
        self.clear_button.setText("Clear")
        self.clear_button.clicked.connect(self.clear_clicked)

        self.delete_button = QtWidgets.QPushButton()
        button_layout.addWidget(self.delete_button)
        self.delete_button.setText("Delete")
        self.delete_button.clicked.connect(self.delete_clicked)

        window_layout.addLayout(button_layout)

        self.welcome_controller.welcome_asset_model.welcome_asset_model_changed.connect(self.populate_asset_selection_box)
        self.welcome_controller.get_all_welcome_assets()

    @pyqtSlot()
    def populate_asset_selection_box(self) -> None:
        self.welcome_selection_box.clear()
        self.assets = self.welcome_controller.welcome_asset_model.contents
        self.welcome_selection_box.addItem("< New >")
        for asset in self.assets:
            self.welcome_selection_box.addItem(asset.Id)
        self.asset_selection_changed()

    def asset_selection_changed(self) -> None:
        selected_index = self.welcome_selection_box.currentIndex()
        if selected_index < 0:
            return
        if "< New >" == self.welcome_selection_box.currentText():
            return
        asset_id = int(self.welcome_selection_box.itemText(selected_index))
        for asset in self.assets:
            if asset.Id == str(asset_id):
                self.selected_asset = asset
                self.welcome_content_type_selection_box.setCurrentIndex(int(self.selected_asset.Content_type)-1)
                self.sequence_field.setText(str(self.selected_asset.Sequence))
                if self.selected_asset.Content_type == 2:   # html
                    self.welcome_content_preview.setHtml(self.selected_asset.Content)
                else:
                    self.welcome_content_preview.setPlainText(self.selected_asset.Content)
                self.welcome_content_edit.setPlainText(self.selected_asset.Content)
                break

    def submit_clicked(self) -> None:
        if "< New >" == self.welcome_selection_box.currentText():
            self.welcome_controller.insert_welcome_asset(self.sequence_field.text(),
                str(self.welcome_content_type_selection_box.currentIndex()+1),
                self.welcome_content_edit.toPlainText())
        else:
            self.welcome_controller.update_welcome_asset(self.selected_asset.Id,
                self.sequence_field.text(),
                str(self.welcome_content_type_selection_box.currentIndex()+1),
                self.welcome_content_edit.toPlainText())

    def clear_clicked(self) -> None:
        self.welcome_content_edit.clear()
        self.welcome_content_preview.clear()

    def delete_clicked(self) -> None:
        if self.selected_asset is not None:
            self.welcome_controller.delete_welcome_asset(self.selected_asset.Id)

