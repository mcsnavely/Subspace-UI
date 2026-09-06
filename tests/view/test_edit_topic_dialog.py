from PyQt5.QtCore import Qt

from view.dialog.edit_topic_dialog import EditTopicDialog


def test_edit_topic_dialog_prefills_and_emits_name(qtbot):
    dialog = EditTopicDialog()
    qtbot.addWidget(dialog)
    emitted = []
    dialog.edit_topic_ok.connect(lambda: emitted.append(dialog.name_input.text()))

    dialog.open_for_topic("Original Name")
    assert dialog.name_input.text() == "Original Name"
    dialog.name_input.setText("Updated Name")
    qtbot.mouseClick(dialog.ok_button, Qt.LeftButton)

    assert emitted == ["Updated Name"]


def test_edit_topic_dialog_rejects_blank_name(qtbot):
    dialog = EditTopicDialog()
    qtbot.addWidget(dialog)
    emitted = []
    dialog.edit_topic_ok.connect(lambda: emitted.append(True))

    dialog.open_for_topic("Original Name")
    dialog.name_input.clear()
    qtbot.mouseClick(dialog.ok_button, Qt.LeftButton)

    assert emitted == []