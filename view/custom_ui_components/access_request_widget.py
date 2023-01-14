from PyQt5 import QtWidgets
from PyQt5.QtWidgets import QHBoxLayout, QWidget, QLabel, QVBoxLayout, QListWidgetItem, \
    QListWidget, QPlainTextEdit, QPushButton


class AccessRequestWindow(QtWidgets.QWidget):
    def __init__(self, access_request_controller, form_dict):
        super().__init__()
        self.__access_request_controller = access_request_controller

        self.setMinimumSize(800, 200)
        self.setMaximumSize(1024, 800)
        self.setWindowTitle("Access Request")

        dash_layout = QHBoxLayout(self)
        self.setLayout(dash_layout)
        dash_sidebar_layout = QVBoxLayout(self)
        dash_layout.addLayout(dash_sidebar_layout)
        notif_side_layout = QVBoxLayout(self)
        dash_layout.addLayout(notif_side_layout)

