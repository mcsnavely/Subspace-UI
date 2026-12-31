# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6.QtCore import Qt

from view.dialog.edit_topic_dialog import EditTopicDialog


def test_edit_topic_dialog_prefills_and_emits_name(qtbot):
    dialog = EditTopicDialog()
    qtbot.addWidget(dialog)
    emitted = []
    dialog.edit_topic_ok.connect(lambda: emitted.append(dialog.name_input.text()))

    dialog.open_for_topic("Original Name")
    assert dialog.name_input.text() == "Original Name"
    dialog.name_input.setText("Updated Name")
    qtbot.mouseClick(dialog.ok_button, Qt.MouseButton.LeftButton)

    assert emitted == ["Updated Name"]


def test_edit_topic_dialog_rejects_blank_name(qtbot):
    dialog = EditTopicDialog()
    qtbot.addWidget(dialog)
    emitted = []
    dialog.edit_topic_ok.connect(lambda: emitted.append(True))

    dialog.open_for_topic("Original Name")
    dialog.name_input.clear()
    qtbot.mouseClick(dialog.ok_button, Qt.MouseButton.LeftButton)

    assert emitted == []


def test_edit_topic_dialog_enter_accepts_modified_nonblank_name(qtbot):
    dialog = EditTopicDialog()
    qtbot.addWidget(dialog)
    emitted = []
    dialog.edit_topic_ok.connect(lambda: emitted.append(dialog.name_input.text()))

    dialog.open_for_topic("Original Name")
    dialog.name_input.setText("Updated Name")
    qtbot.keyClick(dialog.name_input, Qt.Key.Key_Return)

    assert emitted == ["Updated Name"]
    assert not dialog.isVisible()


def test_edit_topic_dialog_enter_cancels_when_name_is_unchanged(qtbot):
    dialog = EditTopicDialog()
    qtbot.addWidget(dialog)
    emitted = []
    dialog.edit_topic_cancel.connect(lambda: emitted.append(True))

    dialog.open_for_topic("Original Name")
    qtbot.keyClick(dialog.name_input, Qt.Key.Key_Return)

    assert emitted == [True]
    assert dialog.name_input.text() == ""
    assert not dialog.isVisible()


def test_edit_topic_dialog_enter_cancels_modified_blank_name(qtbot):
    dialog = EditTopicDialog()
    qtbot.addWidget(dialog)
    emitted = []
    dialog.edit_topic_cancel.connect(lambda: emitted.append(True))

    dialog.open_for_topic("Original Name")
    dialog.name_input.setText("  ")
    qtbot.keyClick(dialog.name_input, Qt.Key.Key_Return)

    assert emitted == [True]
    assert dialog.name_input.text() == ""
    assert not dialog.isVisible()