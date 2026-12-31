# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json

from PyQt6 import QtCore, QtGui, QtWidgets

from tools.network_message_container import MessageWrapper, MessageContainer
from view.custom_ui_components.network_messages.network_message_viewer import NetworkMessageViewer
from view.custom_ui_components.network_messages.message_viewer_field_tab import FieldViewTab


def test_fields_expand_wrap_and_show_complete_scrollable_values(qtbot):
    tabs = QtWidgets.QTabWidget()
    qtbot.addWidget(tabs)
    view = FieldViewTab(tabs)
    tabs.resize(700, 550)
    tabs.show()
    content = "\n".join("line {}: {}".format(i, "long value " * 10) for i in range(50))
    encoded = base64.b64encode(content.encode()).decode()
    view.try_parse_message(MessageWrapper("server", json.dumps({"payload": encoded, "action": "GET"}), True))
    table = view.fields_table
    row = next(row for row in range(table.rowCount()) if table.item(row, 0).text() == "payload")
    table.setCurrentCell(row, 1)
    assert view.field_value.toPlainText() == content
    assert view.field_label.text() == "payload"
    assert table.rowHeight(row) > table.verticalHeader().minimumSectionSize()
    assert table.horizontalHeader().sectionResizeMode(0) == QtWidgets.QHeaderView.ResizeMode.Interactive
    assert table.verticalHeader().sectionResizeMode(row) == QtWidgets.QHeaderView.ResizeMode.Interactive
    table.setRowHeight(row, 240)
    assert table.rowHeight(row) == 240
    qtbot.waitUntil(lambda: view.field_value.verticalScrollBar().maximum() > 0)
    view.field_value.verticalScrollBar().setValue(view.field_value.verticalScrollBar().maximum())
    cursor = view.field_value.textCursor()
    cursor.movePosition(QtGui.QTextCursor.MoveOperation.End)
    view.field_value.setTextCursor(cursor)
    assert view.field_value.textCursor().atEnd()
    before = table.width()
    tabs.resize(900, 650)
    qtbot.waitUntil(lambda: table.width() > before)
    view.decode_fields = False
    row = next(row for row in range(table.rowCount()) if table.item(row, 0).text() == "payload")
    table.setCurrentCell(row, 1)
    assert view.field_value.toPlainText() == encoded


def test_sorted_fields_stay_paired_and_invalid_message_clears_detail(qtbot):
    tabs = QtWidgets.QTabWidget()
    qtbot.addWidget(tabs)
    view = FieldViewTab(tabs)
    view.decode_fields = False
    view.fields_table.sortItems(0, QtCore.Qt.SortOrder.DescendingOrder)
    for values in ({"z": "last", "a": "first"}, {"b": "second", "y": "next"}):
        view.try_parse_message(MessageWrapper("server", json.dumps(values), True))
        table = view.fields_table
        assert {table.item(row, 0).text(): table.item(row, 1).text()
                for row in range(table.rowCount())} == values
    with qtbot.waitSignal(view.empty_fields_signal):
        view.try_parse_message(MessageWrapper("server", "not JSON", True))
    assert view.fields_table.rowCount() == 0
    assert view.field_value.toPlainText() == ""


def test_incoming_messages_preserve_selected_field_scroll_and_text_selection(qtbot):
    container = MessageContainer()
    payload = "\n".join("Payload line {}".format(i) for i in range(100))
    container.add_message(json.dumps({"action": "FIRST", "payload": payload}), "server", True)
    viewer = NetworkMessageViewer(container, skip_timer=True)
    qtbot.addWidget(viewer)
    viewer.show()
    viewer.message_list.setCurrentRow(0)
    viewer.tab_widget.setCurrentIndex(viewer.FIELDS_TAB)
    fields = viewer.tab_widget.widget(viewer.FIELDS_TAB)
    row = next(i for i in range(fields.fields_table.rowCount())
               if fields.fields_table.item(i, 0).text() == "payload")
    fields.fields_table.setCurrentCell(row, 1)
    viewer.activateWindow()
    fields.field_value.setFocus()
    qtbot.waitUntil(lambda: fields.field_value.hasFocus())
    cursor = fields.field_value.textCursor()
    cursor.setPosition(50)
    cursor.setPosition(80, QtGui.QTextCursor.MoveMode.KeepAnchor)
    fields.field_value.setTextCursor(cursor)
    qtbot.waitUntil(lambda: fields.field_value.verticalScrollBar().maximum() > 0)
    fields.field_value.verticalScrollBar().setValue(100)
    scroll = fields.field_value.verticalScrollBar().value()
    selected_text = fields.field_value.textCursor().selectedText()
    message_id = viewer.message_list.currentItem().id

    for i in range(3):
        container.add_message(json.dumps({"action": "NEW", "index": i}), "server", True)
    viewer.refresh_clicked()
    assert viewer.message_list.count() == 4
    assert viewer.message_list.currentItem().id == message_id
    assert fields.fields_table.currentRow() == row
    assert fields.field_label.text() == "payload"
    assert fields.field_value.toPlainText() == payload
    assert fields.field_value.textCursor().selectedText() == selected_text
    assert fields.field_value.verticalScrollBar().value() == scroll
    assert fields.field_value.hasFocus()

    viewer.message_list.setCurrentRow(3)
    assert fields.field_value.toPlainText() != payload
    viewer.search_text.setText("NO_MATCH")
    viewer.search_text_changed()
    assert viewer.message_list.count() == 0
    assert fields.fields_table.rowCount() == 0
    assert fields.field_value.toPlainText() == ""
    assert not viewer.export_button.isEnabled()
    fields.decode_fields = False
    assert fields.fields_table.rowCount() == 0


def test_viewer_offers_help_about(qtbot):
    viewer = NetworkMessageViewer(MessageContainer(), skip_timer=True)
    qtbot.addWidget(viewer)
    assert viewer.about_action.text() == "About SubSpace Network Messages"
    assert viewer.layout().menuBar() is not None
