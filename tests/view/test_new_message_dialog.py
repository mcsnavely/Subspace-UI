from PyQt5.QtCore import Qt

from view.dialog.new_message_dialog import NewMessageDialog


def test_new_message_dialog_rejects_blank_title_or_body(qtbot):
    dialog = NewMessageDialog()
    qtbot.addWidget(dialog)
    emitted = []
    dialog.new_message_ok.connect(lambda: emitted.append(True))

    dialog.show()
    dialog.title_input.setText("Hello")
    qtbot.mouseClick(dialog.save_button, Qt.LeftButton)

    assert emitted == []
    assert dialog.isVisible() is True


def test_new_message_dialog_emits_and_hides_on_save(qtbot):
    dialog = NewMessageDialog()
    qtbot.addWidget(dialog)
    emitted = []
    dialog.new_message_ok.connect(lambda: emitted.append(
        (dialog.title_input.text(), dialog.body_input.toPlainText())))

    dialog.show()
    dialog.title_input.setText("Hello")
    dialog.body_input.setPlainText("Body text")
    qtbot.mouseClick(dialog.save_button, Qt.LeftButton)

    assert emitted == [("Hello", "Body text")]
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
    qtbot.mouseClick(dialog.cancel_button, Qt.LeftButton)

    assert ok_emitted == []
    assert cancel_emitted == [True]
    assert dialog.isVisible() is False


def test_new_message_dialog_clears_fields_on_show(qtbot):
    dialog = NewMessageDialog()
    qtbot.addWidget(dialog)

    dialog.show()
    dialog.title_input.setText("Stale title")
    dialog.body_input.setPlainText("Stale body")
    dialog.recipient_input.setText("stale@example.com")
    dialog.add_recipient()

    dialog.show()

    assert dialog.title_input.text() == ""
    assert dialog.body_input.toPlainText() == ""
    assert dialog.recipient_input.text() == ""
    assert dialog.recipients_list.count() == 0


def test_add_recipient_adds_to_list_and_clears_input(qtbot):
    dialog = NewMessageDialog()
    qtbot.addWidget(dialog)

    dialog.show()
    dialog.recipient_input.setText("alice@example.com")
    dialog.add_recipient()
    dialog.recipient_input.setText("bob@example.com")
    dialog.add_recipient()

    assert dialog.recipients() == ["alice@example.com", "bob@example.com"]
    assert dialog.recipient_input.text() == ""


def test_add_recipient_ignores_blank_input(qtbot):
    dialog = NewMessageDialog()
    qtbot.addWidget(dialog)

    dialog.show()
    dialog.recipient_input.setText("   ")
    dialog.add_recipient()

    assert dialog.recipients() == []


def test_remove_selected_recipients(qtbot):
    dialog = NewMessageDialog()
    qtbot.addWidget(dialog)

    dialog.show()
    dialog.recipient_input.setText("alice@example.com")
    dialog.add_recipient()
    dialog.recipient_input.setText("bob@example.com")
    dialog.add_recipient()

    dialog.recipients_list.item(0).setSelected(True)
    dialog.remove_selected_recipients()

    assert dialog.recipients() == ["bob@example.com"]
