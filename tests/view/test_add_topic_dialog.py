from PyQt5.QtCore import Qt

from view.dialog.add_topic_dialog import AddTopicDialog


def test_add_topic_dialog_rejects_blank_name(qtbot):
    dialog = AddTopicDialog()
    qtbot.addWidget(dialog)
    emitted = []
    dialog.add_topic_ok.connect(lambda: emitted.append(True))

    dialog.show()
    qtbot.mouseClick(dialog.ok_button, Qt.LeftButton)

    assert emitted == []


def test_add_topic_dialog_emits_name(qtbot):
    dialog = AddTopicDialog()
    qtbot.addWidget(dialog)
    emitted = []
    dialog.add_topic_ok.connect(lambda: emitted.append(dialog.name_input.text()))

    dialog.show()
    dialog.name_input.setText("General Chat")
    qtbot.mouseClick(dialog.ok_button, Qt.LeftButton)

    assert emitted == ["General Chat"]