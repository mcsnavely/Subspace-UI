from PyQt6 import QtWidgets


def create_button(parent, text, enabled) -> QtWidgets.QPushButton:
    button = QtWidgets.QPushButton(parent)
    button.setSizePolicy(QtWidgets.QSizePolicy.Policy.Maximum, QtWidgets.QSizePolicy.Policy.Fixed)
    button.setText(text)
    button.setEnabled(enabled)
    return button
