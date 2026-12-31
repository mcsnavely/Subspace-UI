# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6.QtCore import Qt

from view.dialog.new_message_dialog import NewMessageDialog


def test_reply_resets_privacy_to_original_message(qtbot):
    dialog = NewMessageDialog()
    qtbot.addWidget(dialog)
    dialog.open_for_reply("Secret", ">>Body", 24, is_private=True)
    assert dialog.title_input.text() == "RE: Secret"
    assert dialog.is_private()

    dialog.open_for_reply("Public", ">>Body", 24, is_private=False)
    assert dialog.title_input.text() == "RE: Public"
    assert not dialog.is_private()


def test_new_message_dialog_rejects_blank_title_or_body(qtbot):
    dialog = NewMessageDialog()
    qtbot.addWidget(dialog)
    emitted = []
    dialog.new_message_ok.connect(lambda: emitted.append(True))

    dialog.show()
    dialog.title_input.setText("Hello")
    qtbot.mouseClick(dialog.save_button, Qt.MouseButton.LeftButton)

    assert emitted == []
    assert dialog.isVisible() is True


def test_new_message_dialog_waits_for_save_confirmation(qtbot):
    dialog = NewMessageDialog()
    qtbot.addWidget(dialog)
    emitted = []
    dialog.new_message_ok.connect(lambda: emitted.append(
        (dialog.title_input.text(), dialog.body_input.toPlainText())))

    dialog.show()
    dialog.title_input.setText("Hello")
    dialog.body_input.setPlainText("Body text")
    qtbot.mouseClick(dialog.save_button, Qt.MouseButton.LeftButton)

    assert emitted == [("Hello", "Body text")]
    assert dialog.isVisible() is True

    dialog.save_succeeded()

    assert dialog.isVisible() is False


def test_new_message_dialog_cancel_hides_without_emitting_ok(qtbot):
    dialog = NewMessageDialog()
    qtbot.addWidget(dialog)
    ok_emitted = []
    cancel_emitted = []
    dialog.new_message_ok.connect(lambda: ok_emitted.append(True))
    dialog.new_message_cancel.connect(lambda: cancel_emitted.append(True))

    dialog.show()
    dialog.title_input.setText("Hello")
    dialog.body_input.setPlainText("Body text")
    qtbot.mouseClick(dialog.cancel_button, Qt.MouseButton.LeftButton)

    assert ok_emitted == []
    assert cancel_emitted == [True]
    assert dialog.isVisible() is False


def test_new_message_dialog_clears_fields_on_show(qtbot):
    dialog = NewMessageDialog()
    qtbot.addWidget(dialog)

    dialog.show()
    dialog.title_input.setText("Stale title")
    dialog.body_input.setPlainText("Stale body")
    dialog.set_users([{"id": 23, "username": "Stale.User"}])

    dialog.show()

    assert dialog.title_input.text() == ""
    assert dialog.body_input.toPlainText() == ""
    assert dialog.recipients_list.count() == 0
    assert dialog.recipients_status_label.text() == "Loading recipients..."


def test_users_display_names_exclude_current_user_and_store_ids(qtbot):
    dialog = NewMessageDialog()
    qtbot.addWidget(dialog)
    dialog.open_for_new("8")
    dialog.set_users([
        {"id": 8, "username": "Current.User"},
        {"id": 23, "username": "Alice.User"},
        {"id": 24, "username": "Bob.User"},
    ])

    assert dialog.recipients_list.count() == 2
    assert dialog.recipients_list.item(0).text() == "Alice.User"
    assert dialog.recipients_list.item(0).data(Qt.ItemDataRole.UserRole) == "23"
    assert dialog.recipients_list.item(1).text() == "Bob.User"
    assert dialog.recipients() == ["8"]


def test_recipient_list_supports_multiselect_and_default_user(qtbot):
    dialog = NewMessageDialog()
    qtbot.addWidget(dialog)
    dialog.open_for_new("8")
    dialog.set_users([
        {"id": 23, "username": "Alice.User"},
        {"id": 24, "username": "Bob.User"},
    ])

    dialog.recipients_list.item(0).setSelected(True)
    dialog.recipients_list.item(1).setSelected(True)

    assert dialog.recipients() == ["8", "23", "24"]


def test_select_all_and_deselect_all_are_mutually_exclusive(qtbot):
    dialog = NewMessageDialog()
    qtbot.addWidget(dialog)
    dialog.open_for_new("8")
    dialog.set_users([
        {"id": 23, "username": "Alice.User"},
        {"id": 24, "username": "Bob.User"},
    ])

    assert dialog.select_all_control.isChecked() is False
    assert dialog.deselect_all_control.isChecked() is True

    qtbot.mouseClick(dialog.select_all_control, Qt.MouseButton.LeftButton)

    assert dialog.select_all_control.isChecked() is True
    assert dialog.deselect_all_control.isChecked() is False
    assert dialog.recipients() == ["8", "23", "24"]

    qtbot.mouseClick(dialog.deselect_all_control, Qt.MouseButton.LeftButton)

    assert dialog.select_all_control.isChecked() is False
    assert dialog.deselect_all_control.isChecked() is True
    assert dialog.recipients() == ["8"]


def test_edit_preselects_existing_recipients(qtbot):
    dialog = NewMessageDialog()
    qtbot.addWidget(dialog)
    dialog.open_for_edit("Title", "Body", recipient_ids=["24"], default_recipient_id="8")
    dialog.set_users([
        {"id": 8, "username": "Current.User"},
        {"id": 23, "username": "Alice.User"},
        {"id": 24, "username": "Bob.User"},
    ])

    assert dialog.recipients() == ["8", "24"]
    assert dialog.recipients_list.item(1).isSelected() is True


def test_private_checkbox_resets_for_new_and_prefills_for_edit(qtbot):
    dialog = NewMessageDialog()
    qtbot.addWidget(dialog)

    dialog.open_for_edit("Title", "Body", is_private=True)
    assert dialog.private_checkbox.isChecked()
    assert dialog.is_private() is True

    dialog.open_for_new(None)
    assert not dialog.private_checkbox.isChecked()
    assert dialog.is_private() is False

    dialog.private_checkbox.click()
    assert dialog.is_private() is True
