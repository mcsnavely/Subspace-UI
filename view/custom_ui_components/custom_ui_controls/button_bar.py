# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import typing
from typing import Callable

from PyQt6 import QtWidgets
from PyQt6.QtWidgets import QWidget
from utils.color_scheme import on_application_palette_change, status_color
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout


class ButtonBar(QtWidgets.QWidget):

    def __init__(self, enabled: bool, *button_labels: str) -> None:
        super().__init__()
        self.buttons: typing.Dict[str, QtWidgets.QPushButton] = {}
        self.__highlighted_button = None
        self.__notification_unread = False

        for label in button_labels:
            self.buttons[label] = ButtonBar.__create_button(self, label, enabled)

        self.setLayout(ButtonFlowLayout())
        for button in self.buttons.values():
            self.layout().addWidget(button)
        on_application_palette_change(self.__refresh_unread_color)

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

    def __refresh_unread_color(self) -> None:
        # Unread colors are baked into style sheets, so refresh them when the OS switches light/dark.
        if self.__notification_unread:
            self.highlight_button(self.__highlighted_button)

    def set_notification_unread(self, unread: bool) -> None:
        self.__notification_unread = unread
        self.highlight_button(self.__highlighted_button)

    # The listener method passed MUST accept a button parameter.  This will be the button pressed.
    def add_listener(self, button_label: str, listener: Callable[[QtWidgets.QPushButton], None]) -> QtWidgets.QWidget:
        self.buttons[button_label].clicked.connect(lambda: listener(self.buttons[button_label]))
        return self

    def get_button(self, button_label: str) -> QtWidgets.QPushButton:
        return self.buttons[button_label]
