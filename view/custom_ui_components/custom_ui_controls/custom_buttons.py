# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtWidgets


def create_button(parent, text, enabled) -> QtWidgets.QPushButton:
    button = QtWidgets.QPushButton(parent)
    button.setSizePolicy(QtWidgets.QSizePolicy.Policy.Maximum, QtWidgets.QSizePolicy.Policy.Fixed)
    button.setText(text)
    button.setEnabled(enabled)
    return button
