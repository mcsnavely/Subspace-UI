# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import pytest
from PyQt6 import QtCore, QtWidgets

from utils.button_visibility import install_button_visibility


@pytest.mark.parametrize("button_type", [QtWidgets.QPushButton, QtWidgets.QToolButton])
def test_disabled_buttons_hide_and_return_when_enabled(qtbot, qapp, button_type):
    install_button_visibility(qapp)
    parent = QtWidgets.QWidget()
    qtbot.addWidget(parent)
    layout = QtWidgets.QVBoxLayout(parent)
    button = button_type(parent)
    layout.addWidget(button)
    button.setEnabled(False)
    parent.show()
    qtbot.waitUntil(lambda: button.isHidden())
    button.setEnabled(True)
    qtbot.waitUntil(button.isVisible)
    button.setEnabled(False)
    assert button.isHidden()
    button.show()
    assert not button.isVisible()
    button.setEnabled(True)
    qtbot.waitUntil(button.isVisible)


def test_qt_owned_dialog_button_returns_when_enabled_after_wrapper_is_collected(qtbot, qapp):
    import gc
    install_button_visibility(qapp)
    dialog = QtWidgets.QDialog()
    qtbot.addWidget(dialog)
    box = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok, dialog)
    QtWidgets.QVBoxLayout(dialog).addWidget(box)
    box.button(QtWidgets.QDialogButtonBox.StandardButton.Ok).setEnabled(False)
    dialog.show()
    gc.collect()
    assert box.button(QtWidgets.QDialogButtonBox.StandardButton.Ok).isHidden()
    box.button(QtWidgets.QDialogButtonBox.StandardButton.Ok).setEnabled(True)
    qtbot.waitUntil(box.button(QtWidgets.QDialogButtonBox.StandardButton.Ok).isVisible)


def test_disabled_parent_hides_buttons_until_parent_enabled(qtbot, qapp):
    install_button_visibility(qapp)
    parent = QtWidgets.QWidget()
    qtbot.addWidget(parent)
    button = QtWidgets.QPushButton("Action", parent)
    parent.show()
    parent.setEnabled(False)
    assert not button.isVisible()
    parent.setEnabled(True)
    qtbot.waitUntil(button.isVisible)


def test_enabled_but_explicitly_hidden_actions_stay_hidden(qtbot, qapp):
    install_button_visibility(qapp)
    parent = QtWidgets.QWidget()
    qtbot.addWidget(parent)
    button = QtWidgets.QPushButton("Conditional action", parent)
    button.hide()
    button.setEnabled(False)
    parent.show()
    button.setEnabled(True)
    assert button.isHidden()


def test_button_grid_compacts_and_restores_original_order(qtbot, qapp):
    install_button_visibility(qapp)
    parent = QtWidgets.QWidget()
    qtbot.addWidget(parent)
    layout = QtWidgets.QGridLayout(parent)
    buttons = [QtWidgets.QPushButton(str(index), parent) for index in range(6)]
    for index, button in enumerate(buttons):
        layout.addWidget(button, index // 2, index % 2)
    parent.show()
    buttons[0].setEnabled(False)
    buttons[3].hide()
    buttons[4].setEnabled(False)

    def positions(expected):
        return all(layout.getItemPosition(layout.indexOf(buttons[number]))[:2] ==
                   (index // 2, index % 2) for index, number in enumerate(expected))

    qtbot.waitUntil(lambda: positions([1, 2, 5]))
    layout.activate()
    assert buttons[1].y() == buttons[2].y()
    assert buttons[5].x() == buttons[1].x()
    buttons[0].setEnabled(True)
    qtbot.waitUntil(lambda: positions([0, 1, 2, 5]))
    buttons[3].show()
    buttons[4].setEnabled(True)
    qtbot.waitUntil(lambda: positions(list(range(6))))


@pytest.mark.parametrize("layout_type", [QtWidgets.QHBoxLayout, QtWidgets.QVBoxLayout])
def test_box_layout_hidden_buttons_reserve_no_space(qtbot, qapp, layout_type):
    install_button_visibility(qapp)
    parent = QtWidgets.QWidget()
    qtbot.addWidget(parent)
    layout = layout_type(parent)
    layout.setSpacing(6)
    buttons = [QtWidgets.QPushButton(str(index), parent) for index in range(3)]
    for button in buttons:
        layout.addWidget(button)
    layout.addStretch()
    parent.show()
    policy = buttons[1].sizePolicy()
    policy.setRetainSizeWhenHidden(True)
    buttons[1].setSizePolicy(policy)
    buttons[1].setEnabled(False)
    horizontal = layout_type is QtWidgets.QHBoxLayout

    def item(button):
        return layout.itemAt(layout.indexOf(button))

    def gap():
        first = item(buttons[0]).geometry()
        last = item(buttons[2]).geometry()
        if horizontal:
            return last.left() - first.right() - 1
        return last.top() - first.bottom() - 1

    qtbot.waitUntil(lambda: gap() == layout.spacing())
    buttons[1].setEnabled(True)

    def restored_gap():
        middle = item(buttons[1]).geometry()
        button_size = middle.width() if horizontal else middle.height()
        return gap() == button_size + 2 * layout.spacing()

    qtbot.waitUntil(restored_gap)


def test_mixed_form_grid_positions_are_not_rearranged(qtbot, qapp):
    install_button_visibility(qapp)
    parent = QtWidgets.QWidget()
    qtbot.addWidget(parent)
    layout = QtWidgets.QGridLayout(parent)
    label = QtWidgets.QLabel("Field", parent)
    button = QtWidgets.QPushButton("Action", parent)
    layout.addWidget(label, 0, 0)
    layout.addWidget(button, 1, 1)
    parent.show()
    button.setEnabled(False)
    qtbot.wait(1)
    button.setEnabled(True)
    qtbot.wait(1)
    assert layout.getItemPosition(layout.indexOf(button))[:2] == (1, 1)


@pytest.mark.parametrize("button_type", [QtWidgets.QCheckBox, QtWidgets.QRadioButton])
def test_disabled_value_displays_stay_visible(qtbot, qapp, button_type):
    install_button_visibility(qapp)
    parent = QtWidgets.QWidget()
    qtbot.addWidget(parent)
    layout = QtWidgets.QGridLayout(parent)
    first, second = button_type("First", parent), button_type("Second", parent)
    layout.addWidget(first, 0, 0)
    layout.addWidget(second, 0, 1)
    first.setEnabled(False)
    parent.show()
    qtbot.wait(10)
    assert first.isVisible()
    assert layout.getItemPosition(layout.indexOf(first))[:2] == (0, 0)
    parent.setEnabled(False)
    qtbot.wait(10)
    assert first.isVisible() and second.isVisible()
