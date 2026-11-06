from PyQt5 import QtWidgets


def create_button(parent, text, enabled) -> QtWidgets.QPushButton:
    button = QtWidgets.QPushButton(parent)
    button.setSizePolicy(QtWidgets.QSizePolicy.Maximum, QtWidgets.QSizePolicy.Fixed)
    button.setText(text)
    button.setEnabled(enabled)
    return button
