# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6.QtCore import Qt

from view.dialog.add_topic_dialog import AddTopicDialog


def test_add_topic_dialog_rejects_blank_name(qtbot):
    dialog = AddTopicDialog()
    qtbot.addWidget(dialog)
    emitted = []
    dialog.add_topic_ok.connect(lambda: emitted.append(True))

    dialog.show()
    qtbot.mouseClick(dialog.ok_button, Qt.MouseButton.LeftButton)

    assert emitted == []


def test_add_topic_dialog_emits_name(qtbot):
    dialog = AddTopicDialog()
    qtbot.addWidget(dialog)
    emitted = []
    dialog.add_topic_ok.connect(lambda: emitted.append(dialog.name_input.text()))

    dialog.show()
    dialog.name_input.setText("General Chat")
    qtbot.mouseClick(dialog.ok_button, Qt.MouseButton.LeftButton)

    assert emitted == ["General Chat"]


def test_add_topic_dialog_enter_accepts_nonblank_name(qtbot):
    dialog = AddTopicDialog()
    qtbot.addWidget(dialog)
    emitted = []
    dialog.add_topic_ok.connect(lambda: emitted.append(dialog.name_input.text()))

    dialog.show()
    dialog.name_input.setText("General Chat")
    qtbot.keyClick(dialog.name_input, Qt.Key.Key_Return)

    assert emitted == ["General Chat"]
    assert not dialog.isVisible()


def test_add_topic_dialog_enter_cancels_blank_name(qtbot):
    dialog = AddTopicDialog()
    qtbot.addWidget(dialog)
    emitted = []
    dialog.add_topic_cancel.connect(lambda: emitted.append(True))

    dialog.show()
    dialog.name_input.setText("  ")
    qtbot.keyClick(dialog.name_input, Qt.Key.Key_Return)

    assert emitted == [True]
    assert dialog.name_input.text() == ""
    assert not dialog.isVisible()