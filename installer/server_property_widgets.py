# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtCore, QtGui, QtWidgets

from installer.server_properties import (
    BOOLEAN_PROPERTIES,
    CHOICE_PROPERTIES,
    INTEGER_PROPERTIES,
    PASSWORD_PROPERTIES,
    REQUIRED_PROPERTY_VALUES,
)


def create_property_editor(key, parent=None, installation=False):
    if key in BOOLEAN_PROPERTIES:
        editor = QtWidgets.QComboBox(parent)
        editor.addItem("Enabled", "true")
        editor.addItem("Disabled", "false")
        if key in REQUIRED_PROPERTY_VALUES:
            editor.setEnabled(False)
            editor.setToolTip("Required by the SubSpace server.")
        return editor
    if key in CHOICE_PROPERTIES:
        editor = QtWidgets.QComboBox(parent)
        editor.addItems(CHOICE_PROPERTIES[key])
        return editor
    if key == "server.port":
        editor = QtWidgets.QSpinBox(parent)
        editor.setRange(1024 if installation else 1, 65535)
        return editor
    editor = QtWidgets.QLineEdit(parent)
    if key == "spring.application.name":
        editor.setReadOnly(True)
    if key in PASSWORD_PROPERTIES:
        editor.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
    if key in INTEGER_PROPERTIES:
        editor.setValidator(QtGui.QRegularExpressionValidator(
            QtCore.QRegularExpression("[1-9][0-9]{0,9}"), editor))
        editor.setPlaceholderText("Positive number")
    return editor


def set_property_editor_value(key, editor, value):
    if key in BOOLEAN_PROPERTIES:
        editor.setCurrentIndex(0 if str(value).lower() == "true" else 1)
    elif key in CHOICE_PROPERTIES:
        editor.setCurrentText(str(value).lower())
    elif key == "server.port":
        editor.setValue(int(value))
    else:
        editor.setText(str(value))


def property_editor_value(key, editor):
    if key in BOOLEAN_PROPERTIES:
        return editor.currentData()
    if key in CHOICE_PROPERTIES:
        return editor.currentText()
    if key == "server.port":
        return str(editor.value())
    return editor.text()
