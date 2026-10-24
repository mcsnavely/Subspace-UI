import typing
from typing import Callable

from PyQt5 import QtWidgets
from PyQt5.QtWidgets import QHBoxLayout, QWidget
from utils.color_scheme import status_color


class ButtonBar(QtWidgets.QWidget):

    def __init__(self, enabled: bool, *button_labels: str, columns: int = 0) -> None:
        super().__init__()
        self.buttons: typing.Dict[str, QtWidgets.QPushButton] = {}
        self.__highlighted_button = None
        self.__notification_unread = False

        for label in button_labels:
            self.buttons[label] = ButtonBar.__create_button(self, label, enabled)

        self.setLayout(QtWidgets.QGridLayout() if columns else QHBoxLayout())
        for index, button in enumerate(self.buttons.values()):
            if columns:
                self.layout().addWidget(button, index // columns, index % columns)
            else:
                self.layout().addWidget(button)

    @staticmethod
    def __create_button(parent: QWidget | None, text: str, enabled: bool) -> QtWidgets.QPushButton:
        button = QtWidgets.QPushButton(parent)
        button.setText(text)
        button.setEnabled(enabled)
        return button

    def set_state(self, enabled: bool, *button_labels: str) -> QtWidgets.QWidget:
        for label in button_labels:
            self.buttons[label].setEnabled(enabled)
        return self

    def highlight_button(self, button_label: str | None) -> None:
        self.__highlighted_button = button_label
        for label, button in self.buttons.items():
            colors = ""
            if label == button_label:
                colors = "background-color: palette(highlight); color: palette(highlighted-text);"
            if label == "Notifications" and self.__notification_unread:
                role = "attention_selected" if label == button_label else "attention"
                colors += "color: {};".format(status_color(role).name())
            button.setStyleSheet("QPushButton{" + colors + "}" if colors else "")

    def set_notification_unread(self, unread: bool) -> None:
        self.__notification_unread = unread
        self.highlight_button(self.__highlighted_button)

    # The listener method passed MUST accept a button parameter.  This will be the button pressed.
    def add_listener(self, button_label: str, listener: Callable[[QtWidgets.QPushButton], None]) -> QtWidgets.QWidget:
        self.buttons[button_label].clicked.connect(lambda: listener(self.buttons[button_label]))
        return self

    def get_button(self, button_label: str) -> QtWidgets.QPushButton:
        return self.buttons[button_label]
