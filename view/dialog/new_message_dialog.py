from PyQt5 import QtCore, QtWidgets
from PyQt5.QtCore import pyqtSignal, pyqtSlot
from PyQt5.QtWidgets import (QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                              QPushButton, QTextEdit, QVBoxLayout, QWidget)


class NewMessageDialog(QWidget):
    new_message_ok = pyqtSignal()
    new_message_cancel = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setWindowModality(QtCore.Qt.ApplicationModal)
        self.setWindowTitle("New Message")
        self.setMinimumSize(760, 420)
        self.setMaximumSize(960, 600)

        layout = QVBoxLayout()
        content_layout = QHBoxLayout()
        layout.addLayout(content_layout)

        message_layout = QVBoxLayout()
        content_layout.addLayout(message_layout, 2)

        message_layout.addWidget(QLabel("Title"))
        self.title_input = QLineEdit()
        self.title_input.setMaxLength(256)
        message_layout.addWidget(self.title_input)

        message_layout.addWidget(QLabel("Body"))
        self.body_input = QTextEdit()
        self.body_input.setMinimumHeight(180)
        message_layout.addWidget(self.body_input)

        recipients_layout = QVBoxLayout()
        content_layout.addLayout(recipients_layout, 1)

        recipients_layout.addWidget(QLabel("Recipients"))
        self.recipient_input = QLineEdit()
        self.recipient_input.setPlaceholderText("Add recipient")
        recipients_layout.addWidget(self.recipient_input)

        self.recipients_list = QListWidget()
        self.recipients_list.setSelectionMode(QListWidget.ExtendedSelection)
        recipients_layout.addWidget(self.recipients_list)

        recipient_button_layout = QHBoxLayout()
        self.add_recipient_button = QPushButton("Add")
        self.add_recipient_button.clicked.connect(self.add_recipient)
        recipient_button_layout.addWidget(self.add_recipient_button)

        self.remove_recipient_button = QPushButton("Remove Selected")
        self.remove_recipient_button.clicked.connect(self.remove_selected_recipients)
        recipient_button_layout.addWidget(self.remove_recipient_button)
        recipients_layout.addLayout(recipient_button_layout)

        button_layout = QHBoxLayout()
        layout.addLayout(button_layout)

        self.save_button = QtWidgets.QPushButton("Save")
        self.save_button.clicked.connect(self.save_pressed)
        button_layout.addWidget(self.save_button)

        self.cancel_button = QtWidgets.QPushButton("Cancel")
        self.cancel_button.clicked.connect(self.cancel_pressed)
        button_layout.addWidget(self.cancel_button)

        self.setLayout(layout)

    def show(self) -> None:
        self.setWindowTitle("New Message")
        self.title_input.clear()
        self.body_input.clear()
        self.recipient_input.clear()
        self.recipients_list.clear()
        super().show()

    def open_for_edit(self, title: str, body: str) -> None:
        self.setWindowTitle("Edit Message")
        self.title_input.setText(title)
        self.body_input.setPlainText(body)
        self.recipient_input.clear()
        self.recipients_list.clear()
        super().show()

    def recipients(self) -> list:
        return [self.recipients_list.item(index).text()
                for index in range(self.recipients_list.count())]

    @pyqtSlot()
    def add_recipient(self):
        recipient = self.recipient_input.text().strip()
        if recipient:
            self.recipients_list.addItem(QListWidgetItem(recipient))
            self.recipient_input.clear()

    @pyqtSlot()
    def remove_selected_recipients(self):
        for item in self.recipients_list.selectedItems():
            self.recipients_list.takeItem(self.recipients_list.row(item))

    @pyqtSlot()
    def save_pressed(self):
        if self.title_input.text().strip() and self.body_input.toPlainText().strip():
            self.new_message_ok.emit()
            self.hide()

    @pyqtSlot()
    def cancel_pressed(self):
        self.new_message_cancel.emit()
        self.hide()
