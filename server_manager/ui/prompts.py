# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

"""Native-feeling alerts and pickers. Kept separate so tests can replace them without showing modal UI."""
from PyQt6 import QtWidgets


def _alert(parent, icon, title, text, informative=""):
    box = QtWidgets.QMessageBox(icon, title, text, QtWidgets.QMessageBox.StandardButton.NoButton, parent)
    if informative:
        box.setInformativeText(informative)
    return box


def confirm(parent, title, text, informative="", action="OK", destructive=False):
    """Ask before an action; on macOS a window-modal message box is shown as a sheet."""
    box = _alert(parent, QtWidgets.QMessageBox.Icon.Warning if destructive else QtWidgets.QMessageBox.Icon.Question,
                 title, text, informative)
    accept = box.addButton(action, QtWidgets.QMessageBox.ButtonRole.DestructiveRole if destructive
                           else QtWidgets.QMessageBox.ButtonRole.AcceptRole)
    cancel = box.addButton(QtWidgets.QMessageBox.StandardButton.Cancel)
    box.setDefaultButton(cancel if destructive else accept)
    box.setEscapeButton(cancel)
    box.exec()
    return box.clickedButton() is accept


def show_error(parent, title, text, informative=""):
    box = _alert(parent, QtWidgets.QMessageBox.Icon.Critical, title, text, informative)
    box.addButton(QtWidgets.QMessageBox.StandardButton.Ok)
    box.exec()


def show_information(parent, title, text, informative=""):
    box = _alert(parent, QtWidgets.QMessageBox.Icon.Information, title, text, informative)
    box.addButton(QtWidgets.QMessageBox.StandardButton.Ok)
    box.exec()


def choose_directory(parent, title, start=""):
    return QtWidgets.QFileDialog.getExistingDirectory(parent, title, start)


def edit(dialog):
    """Run an editor dialog and report whether it was saved."""
    return dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted
