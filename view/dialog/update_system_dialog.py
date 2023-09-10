from PyQt5 import QtCore, QtWidgets
from PyQt5.QtCore import pyqtSignal, pyqtSlot
from PyQt5.QtWidgets import QHBoxLayout, QFormLayout, QWidget, QVBoxLayout, QLineEdit


class UpdateSystemDialog(QWidget):
    update_system_ok = pyqtSignal()
    update_system_cancel = pyqtSignal()

    def __init__(self, system_to_update):
        super().__init__()
        self.__system_to_update = system_to_update

        self.setWindowModality(QtCore.Qt.ApplicationModal)
        self.setWindowTitle("Update Remote System")
        self.setMinimumSize(400, 160)
        self.setMaximumSize(480, 200)

        vertical_layout_widget = QVBoxLayout()
        flo = QFormLayout()
        button_layout = QHBoxLayout()

        vertical_layout_widget.addLayout(flo)
        vertical_layout_widget.addLayout(button_layout)

        name_input = QLineEdit()
        self.name_input = name_input
        name_input.setMaxLength(128)
        name_input.setMinimumSize(280, 20)
        name_input.setMaximumSize(480, 20)

        ip_input = QLineEdit()
        self.ip_input = ip_input
        ip_input.setMaxLength(1024)
        ip_input.setMinimumSize(280, 20)
        ip_input.setMaximumSize(480, 20)

        user_id_input = QLineEdit()
        self.user_id_input = user_id_input
        user_id_input.setMaxLength(1024)
        user_id_input.setMinimumSize(280, 20)
        user_id_input.setMaximumSize(480, 20)

        user_name_input = QLineEdit()
        self.user_name_input = user_name_input
        user_name_input.setMaxLength(1024)
        user_name_input.setMinimumSize(280, 20)
        user_name_input.setMaximumSize(480, 20)

        password_input = QLineEdit()
        self.password_input = password_input
        password_input.setMaxLength(1024)
        password_input.setMinimumSize(280, 20)
        password_input.setMaximumSize(480, 20)

        flo.addRow("Name", name_input)
        flo.addRow("Ip Address:Port", ip_input)
        flo.addRow("User Id", user_id_input)
        flo.addRow("User Name", user_name_input)
        flo.addRow("Password", password_input)

        ok_button = QtWidgets.QPushButton()
        self.ok_button = ok_button
        ok_button.setObjectName("ok_button")
        ok_button.setText("OK")
        ok_button.clicked.connect(self.ok_pressed)
        button_layout.addWidget(ok_button)

        cancel_button = QtWidgets.QPushButton()
        self.cancel_button = cancel_button
        cancel_button.setObjectName("cancel_button")
        cancel_button.setText("Cancel")
        cancel_button.clicked.connect(self.cancel_pressed)
        button_layout.addWidget(cancel_button)

        self.setLayout(vertical_layout_widget)

    def show(self) -> None:
        self.name_input.setText(self.__system_to_update.SystemName)
        self.ip_input.setText(self.__system_to_update.IpAddress)
        self.user_id_input.setText(self.__system_to_update.UserId)
        self.user_name_input.setText(self.__system_to_update.UserName)
        self.password_input.setText(self.__system_to_update.Password)
        super().show()

    @pyqtSlot()
    def ok_pressed(self):
        changed = False
        if self.password_input.text() != self.__system_to_update.Password or \
                self.user_name_input.text() != self.__system_to_update.UserName or \
                self.user_id_input.text() != self.__system_to_update.UserId or \
                self.ip_input.text() != self.__system_to_update.IpAddress or \
                self.name_input.text() != self.__system_to_update.SystemName:
            changed = True

        if changed and len(self.password_input.text()) > 0 and \
                len(self.user_name_input.text()) > 0 and \
                len(self.user_id_input.text()) > 0 and \
                len(self.ip_input.text()) > 0 and \
                len(self.name_input.text()) > 0:
            self.update_system_ok.emit()
            self.hide()

    @pyqtSlot()
    def cancel_pressed(self):
        self.name_input.clear()
        self.user_id_input.clear()
        self.ip_input.clear()
        self.user_name_input.clear()
        self.password_input.clear()
        self.update_system_cancel.emit()
        self.hide()
