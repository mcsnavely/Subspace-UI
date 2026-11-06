from PyQt5 import QtWidgets, QtCore
from PyQt5.QtCore import pyqtSlot, pyqtSignal
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLineEdit, QFormLayout
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout


class AddPluginDialog(QWidget):
    add_plugin_ok = pyqtSignal()
    add_plugin_cancel = pyqtSignal()

    def __init__(self):
        super().__init__()

        self.setWindowModality(QtCore.Qt.ApplicationModal)
        self.setWindowTitle("Add New Plugin")
        self.setMinimumSize(400, 160)
        self.setMaximumSize(480, 200)

        vertical_layout_widget = QVBoxLayout()
        flo = QFormLayout()
        button_layout = ButtonFlowLayout()

        vertical_layout_widget.addLayout(flo)
        vertical_layout_widget.addLayout(button_layout)

        name_input = QLineEdit()
        self.name_input = name_input
        name_input.setMaxLength(128)
        name_input.setMinimumSize(280, 20)
        name_input.setMaximumSize(480, 20)

        version_input = QLineEdit()
        self.version_input = version_input
        version_input.setMaxLength(1024)
        version_input.setMinimumSize(280, 20)
        version_input.setMaximumSize(480, 20)

        key_input = QLineEdit()
        self.key_input = key_input
        key_input.setMaxLength(1024)
        key_input.setMinimumSize(280, 20)
        key_input.setMaximumSize(480, 20)

        description_input = QLineEdit()
        self.description_input = description_input
        description_input.setMaxLength(1024)
        description_input.setMinimumSize(280, 20)
        description_input.setMaximumSize(480, 20)

        flo.addRow("Name", name_input)
        flo.addRow("Version", version_input)
        flo.addRow("Key", key_input)
        flo.addRow("Description", description_input)

        ok_button = QtWidgets.QPushButton()
        self.ok_button = ok_button
        ok_button.setObjectName("ok_button")
        ok_button.setText("OK")
        ok_button.clicked.connect(self.ok_pressed)
        button_layout.addWidget(ok_button)

        cancel_button = QtWidgets.QPushButton()
        self.cancel_button = cancel_button
        cancel_button.setObjectName("reset_button")
        cancel_button.setText("Cancel")
        cancel_button.clicked.connect(self.cancel_pressed)
        button_layout.addWidget(cancel_button)

        self.setLayout(vertical_layout_widget)

    def show(self) -> None:
        self.name_input.setText("")
        self.version_input.setText("")
        self.key_input.setText("")
        self.description_input.setText("")
        super().show()

    @pyqtSlot()
    def ok_pressed(self):
        if len(self.description_input.text()) and \
                len(self.key_input.text()) and \
                len(self.version_input.text()) > 0 and \
                len(self.name_input.text()) > 0:
            self.add_plugin_ok.emit()
            self.hide()

    @pyqtSlot()
    def cancel_pressed(self):
        self.name_input.clear()
        self.version_input.clear()
        self.key_input.clear()
        self.description_input.clear()
        self.add_plugin_cancel.emit()
        self.hide()
