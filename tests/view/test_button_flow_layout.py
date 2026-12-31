# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtCore, QtWidgets

from utils.button_visibility import install_button_visibility
from view.custom_ui_components.custom_ui_controls.button_bar import ButtonBar
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout
from view.custom_ui_components.custom_ui_controls.custom_buttons import create_button


def group(qtbot, labels=("New", "Edit Selected", "Delete Selected")):
    widget = QtWidgets.QWidget()
    qtbot.addWidget(widget)
    layout = ButtonFlowLayout(widget)
    buttons = [QtWidgets.QPushButton(text) for text in labels]
    for button in buttons:
        layout.addWidget(button)
    widget.show()
    qtbot.wait(1)
    return widget, layout, buttons


def test_full_text_buttons_wrap_at_exact_width_and_match_widest_when_stacked(qtbot):
    widget, layout, buttons = group(qtbot)
    hints = [button.sizeHint() for button in buttons]
    width = sum(size.width() for size in hints) + 2 * layout.spacing()
    height = max(size.height() for size in hints)
    assert layout.heightForWidth(width) == height
    widest = max(size.width() for size in hints)
    columns = max(1, (width - 1 + layout.spacing()) // (widest + layout.spacing()))
    rows = (len(buttons) + columns - 1) // columns
    assert layout.heightForWidth(width - 1) == rows * height + (rows - 1) * layout.spacing()
    for available in (width + 500, width - 1, width):
        widget.resize(available, 200)
        qtbot.wait(1)
        layout.activate()
        if available < width:
            assert all(button.width() == widest for button in buttons)
            assert buttons[2].y() > buttons[1].y()
        else:
            assert all(button.size() == hint for button, hint in zip(buttons, hints))
            assert buttons[1].x() == buttons[0].width() + layout.spacing()
            assert buttons[2].y() == buttons[1].y()
    assert layout.hasHeightForWidth()
    assert not layout.expandingDirections()


def test_nested_group_gets_height_for_wrapped_rows(qtbot):
    widget = QtWidgets.QWidget()
    qtbot.addWidget(widget)
    outer = QtWidgets.QVBoxLayout(widget)
    flow = ButtonFlowLayout()
    buttons = [QtWidgets.QPushButton(text) for text in ("First Action", "Second Action", "Third Action")]
    for button in buttons:
        flow.addWidget(button)
    outer.addLayout(flow)
    outer.addWidget(QtWidgets.QLineEdit())
    widget.resize(180, 250)
    widget.show()
    qtbot.wait(1)
    assert buttons[2].y() > buttons[0].y()
    assert outer.itemAt(1).geometry().top() >= buttons[2].geometry().bottom()
    widget.resize(900, 250)
    qtbot.wait(1)
    assert len({button.y() for button in buttons}) == 1


def test_fixed_size_button_keeps_its_width_in_a_wrapped_row(qtbot):
    widget, layout, (first, second, help_button, last) = group(
        qtbot, ("First Wide Action", "Second Wide Action", "?", "Save"))
    help_button.setFixedSize(22, 22)
    widest = max(button.sizeHint().width() for button in (first, second, last))
    widget.resize(widest + layout.spacing() + help_button.width(), 200)
    layout.activate()
    assert first.y() < second.y() == help_button.y() < last.y()
    assert help_button.x() == second.geometry().right() + 1 + layout.spacing()


def test_hidden_buttons_compact_and_restore_in_order(qtbot, qapp):
    install_button_visibility(qapp)
    widget, layout, buttons = group(qtbot)
    widget.resize(900, 200)
    buttons[1].setEnabled(False)
    qtbot.waitUntil(lambda: buttons[1].isHidden())
    layout.activate()
    assert buttons[2].x() == buttons[0].width() + layout.spacing()
    buttons[1].setEnabled(True)
    qtbot.waitUntil(buttons[1].isVisible)
    layout.activate()
    assert buttons[2].x() == buttons[1].geometry().right() + 1 + layout.spacing()
    buttons[2].hide()
    assert layout.minimumSize() == buttons[0].sizeHint().expandedTo(buttons[1].sizeHint())


def test_changed_labels_and_fonts_update_natural_width(qtbot):
    widget, layout, buttons = group(qtbot, ("Save", "Cancel"))
    widget.resize(900, 200)
    before = buttons[0].sizeHint().width()
    buttons[0].setText("Save all selected configuration changes")
    font = buttons[0].font()
    font.setPointSize(font.pointSize() + 4)
    buttons[0].setFont(font)
    qtbot.wait(1)
    layout.activate()
    assert buttons[0].width() == buttons[0].sizeHint().width() > before
    assert buttons[1].x() == buttons[0].width() + layout.spacing()


def test_margins_rtl_and_nonzero_origin(qtbot):
    widget, layout, buttons = group(qtbot, ("Save", "Cancel"))
    layout.setContentsMargins(7, 9, 11, 13)
    widget.setLayoutDirection(QtCore.Qt.LayoutDirection.RightToLeft)
    rect = QtCore.QRect(20, 30, 500, 100)
    layout.setGeometry(rect)
    assert buttons[0].geometry().right() == rect.right() - 11
    assert buttons[1].geometry().right() == buttons[0].x() - layout.spacing() - 1
    assert buttons[0].y() == 39
    assert layout.heightForWidth(500) == max(button.sizeHint().height() for button in buttons) + 22
    assert layout.minimumSize().width() == max(button.sizeHint().width() for button in buttons) + 18


def test_empty_layout_item_lifecycle_and_unparented_geometry(qapp):
    layout = ButtonFlowLayout()
    assert layout.count() == 0
    assert layout.sizeHint() == QtCore.QSize(0, 0)
    assert layout.heightForWidth(0) == 0
    assert layout.itemAt(-1) is None
    assert layout.takeAt(0) is None
    label = QtWidgets.QLabel("Action group")
    label.show()
    item = QtWidgets.QWidgetItem(label)
    layout.addItem(item)
    assert layout.itemAt(0) is item
    assert layout.itemAt(1) is None
    layout.setSpacing(-1)
    layout.setGeometry(QtCore.QRect(0, 0, 1, 100))
    assert item.geometry().size() == label.sizeHint()
    assert layout.takeAt(-1) is None
    assert layout.takeAt(0) is item
    assert layout.count() == 0
    label.close()


def test_button_bar_and_factory_keep_behavior_and_natural_sizing(qtbot):
    bar = ButtonBar(True, "Welcome", "Notifications")
    qtbot.addWidget(bar)
    clicked = []
    bar.add_listener("Welcome", clicked.append)
    bar.resize(900, 100)
    bar.show()
    qtbot.wait(1)
    button = bar.get_button("Welcome")
    button.click()
    assert clicked == [button]
    assert button.size() == button.sizeHint()
    bar.set_state(False, "Welcome")
    assert not button.isEnabled()
    created = create_button(bar, "Tiny", True)
    assert created.minimumWidth() == 0
    assert created.sizePolicy().horizontalPolicy() == QtWidgets.QSizePolicy.Policy.Maximum
