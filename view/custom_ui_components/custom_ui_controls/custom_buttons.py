from PyQt5 import QtWidgets


def create_button(parent, text, enabled) -> QtWidgets.QPushButton:
    button = QtWidgets.QPushButton(parent)
    button.setMinimumSize(150, 40)
    button.setText(text)
    button.setEnabled(enabled)
    return button

