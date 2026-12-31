# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import re

from PyQt6 import QtWidgets, QtCore
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QTableWidgetItem


class FieldViewTab(QtWidgets.QWidget):
    empty_fields_signal = pyqtSignal()

    base64_pattern = re.compile("^([A-Za-z0-9+/]{4})*([A-Za-z0-9+/]{4}|[A-Za-z0-9+/]{3}=|[A-Za-z0-9+/]{2}==)$")

    @staticmethod
    def is_base64_encoded(s) -> bool:
        if not isinstance(s, str):
            return False
        if not s or len(s) < 1:
            return False
        else:
            return FieldViewTab.base64_pattern.fullmatch(s) is not None

    def __init__(self, tab_widget):
        super().__init__()
        self.is_accepting_user_input = False
        self.setObjectName("fields_tab")
        self._decode = True
        self._wrapped_message = None
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        splitter = QtWidgets.QSplitter(QtCore.Qt.Orientation.Vertical, self)
        layout.addWidget(splitter)

        fields_table = QtWidgets.QTableWidget(self)
        self.fields_table = fields_table
        fields_table.setWordWrap(True)
        fields_table.setSortingEnabled(True)
        fields_table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        fields_table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        fields_table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        fields_table.setVerticalScrollMode(QtWidgets.QAbstractItemView.ScrollMode.ScrollPerPixel)
        fields_table.setHorizontalScrollMode(QtWidgets.QAbstractItemView.ScrollMode.ScrollPerPixel)
        fields_table.setColumnCount(2)
        fields_table.setHorizontalHeaderLabels(["Name", "Value"])
        fields_table.setRowCount(0)
        fields_table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.Interactive)
        fields_table.horizontalHeader().setStretchLastSection(True)
        fields_table.verticalHeader().setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.Interactive)
        fields_table.horizontalHeader().sectionResized.connect(self.resize_field_rows)
        fields_table.currentCellChanged.connect(self.show_field_value)
        splitter.addWidget(fields_table)

        detail = QtWidgets.QWidget()
        detail_layout = QtWidgets.QVBoxLayout(detail)
        detail_layout.setContentsMargins(0, 0, 0, 0)
        self.field_label = QtWidgets.QLabel("Select a field to view its full value")
        self.field_label.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        detail_layout.addWidget(self.field_label)
        self.field_value = QtWidgets.QPlainTextEdit()
        self.field_value.setReadOnly(True)
        self.field_value.setLineWrapMode(QtWidgets.QPlainTextEdit.LineWrapMode.WidgetWidth)
        detail_layout.addWidget(self.field_value)
        splitter.addWidget(detail)
        splitter.setChildrenCollapsible(False)
        splitter.setSizes([450, 200])

        tab_widget.addTab(self, "Fields")

    def clear(self):
        self._wrapped_message = None
        self.fields_table.setRowCount(0)
        self.field_value.clear()
        self.field_label.setText("Select a field to view its full value")

    def try_parse_message(self, wrapped_message):
        if wrapped_message.raw_message is None:
            return

        self.field_value.clear()
        self.field_label.setText("Select a field to view its full value")
        self.fields_table.setSortingEnabled(False)
        self.fields_table.clearContents()
        if wrapped_message.parsed_message is None:
            self._wrapped_message = None
            self.fields_table.setRowCount(0)
            self.empty_fields_signal.emit()
        else:
            msg_dict = wrapped_message.parsed_message
            self.fields_table.setRowCount(len(msg_dict))
            row = 0
            for key, value in msg_dict.items():
                self.fields_table.setItem(row, 0, QTableWidgetItem(str(key)))

                try:
                    if self._decode and FieldViewTab.is_base64_encoded(str(value)):
                        self.fields_table.setItem(row, 1, QTableWidgetItem(base64.b64decode(str(value)).decode("utf-8")))
                    else:
                        self.fields_table.setItem(row, 1, QTableWidgetItem(str(value)))
                except Exception:
                    self.fields_table.setItem(row, 1, QTableWidgetItem(str(value)))

                row += 1

            self._wrapped_message = wrapped_message

        self.fields_table.setSortingEnabled(True)
        self.fields_table.setColumnWidth(0, 180)
        self.resize_field_rows()
        if self.fields_table.rowCount():
            self.fields_table.setCurrentCell(0, 1)
            self.show_field_value()

    def resize_field_rows(self, *_):
        self.fields_table.resizeRowsToContents()
        # Keep very large payloads from consuming the entire table; the detail pane has no content limit.
        for row in range(self.fields_table.rowCount()):
            if self.fields_table.rowHeight(row) > 180:
                self.fields_table.setRowHeight(row, 180)

    def show_field_value(self, *_):
        row = self.fields_table.currentRow()
        name = self.fields_table.item(row, 0)
        value = self.fields_table.item(row, 1)
        if name is not None and value is not None:
            self.field_label.setText(name.text())
            self.field_value.setPlainText(value.text())

    @property
    def decode_fields(self):
        return self._decode

    @decode_fields.setter
    def decode_fields(self, value):
        if value != self._decode:
            self._decode = value
            if self._wrapped_message is not None:
                self.try_parse_message(self._wrapped_message)
