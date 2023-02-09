import base64
import json
import re

from PyQt5 import QtWidgets, QtCore
from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import QTableWidgetItem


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
        self.setObjectName("raw_tab")
        self._decode = True
        self._wrapped_message = None

        fields_table = QtWidgets.QTableWidget(self)
        self.fields_table = fields_table
        fields_table.setWordWrap(True)
        fields_table.setSortingEnabled(True)
        fields_table.setGeometry(QtCore.QRect(5, 5, 900, 700))
        fields_table.setColumnCount(2)
        fields_table.setHorizontalHeaderLabels(["Name", "Value"])
        fields_table.setRowCount(0)

        tab_widget.addTab(self, "Fields")

    def try_parse_message(self, wrapped_message):
        if wrapped_message.raw_message is None:
            return

        try:
            msg_dict = json.loads(wrapped_message.raw_message)
            self.fields_table.setRowCount(len(msg_dict))
            row = 0
            for key, value in msg_dict.items():
                self.fields_table.setRowHeight(row, 15)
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
        except Exception as e:
            self._wrapped_message = None
            print("JSON parse error:", e)
            self.fields_table.setRowCount(0)
            self.empty_fields_signal.emit()

        self.fields_table.resizeColumnsToContents()

    @property
    def decode_fields(self):
        return self._decode

    @decode_fields.setter
    def decode_fields(self, value):
        if value != self._decode:
            self._decode = value
            if self._wrapped_message is not None:
                self.try_parse_message(self._wrapped_message)

