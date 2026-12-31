# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from uuid import uuid4

from PyQt6 import QtCore, QtGui, QtWidgets
from utils.color_scheme import status_color
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout
from view.custom_ui_components.custom_ui_controls.compact_layout import compact_layout


class RoleAuthorizationTab(QtWidgets.QWidget):
    FIELDS = ("component", "action", "fieldName")
    GET = "GET_ALL_ROLE_FIELD_MAPPINGS"
    CREATE = "CREATE_ROLE_FIELD_MAPPINGS"
    UPDATE = "UPDATE_ROLE_FIELD_MAPPINGS"
    DELETE = "DELETE_ROLE_FIELD_MAPPINGS"

    def __init__(self, tab_widget, admin_controller):
        super().__init__()
        self.setObjectName("role_authorization_tab")
        self.__controller = admin_controller
        self._loaded = False
        self._pending = None
        self._queue = []
        self._deleted = []

        layout = QtWidgets.QVBoxLayout(self)
        description = QtWidgets.QLabel(
            "Each mapping connects a request's Component and Action to a boolean permission field "
            "in a user role (Role Fieldname). The request is allowed when that permission is enabled "
            "in an applicable role. Super-admin roles bypass this check.")
        description.setWordWrap(True)
        layout.addWidget(description)

        self.table_widget = QtWidgets.QTableWidget(0, 3, self)
        self.table_widget.setObjectName("role_authorization_table")
        self.table_widget.setHorizontalHeaderLabels(["Component", "Action", "Role Fieldname"])
        self.table_widget.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.Stretch)
        self.table_widget.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_widget.itemChanged.connect(self.cell_modified)
        self.table_widget.itemSelectionChanged.connect(self.update_controls)
        layout.addWidget(self.table_widget)

        buttons = ButtonFlowLayout()
        self.add_button = QtWidgets.QPushButton("Add Row", self)
        self.delete_button = QtWidgets.QPushButton("Delete Row", self)
        self.save_button = QtWidgets.QPushButton("Save Changes", self)
        for button, handler in ((self.add_button, self.add_row),
                                (self.delete_button, self.delete_rows),
                                (self.save_button, self.save_changes)):
            button.clicked.connect(handler)
            buttons.addWidget(button)
        layout.addLayout(buttons)
        self.status_label = QtWidgets.QLabel(self)
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        self.__controller.role_field_mappings_response.connect(self.received_response)
        tab_widget.addTab(self, "Role Authorization")
        tab_widget.currentChanged.connect(
            lambda index: self.refresh() if tab_widget.widget(index) is self else None)
        self.update_controls()
        compact_layout(self)

    def row_mapping(self, row):
        original = self.table_widget.item(row, 0).data(QtCore.Qt.ItemDataRole.UserRole)
        return dict(id=original["id"] if original else 0,
                    **{field: self.table_widget.item(row, column).text()
                       for column, field in enumerate(self.FIELDS)})

    def has_changes(self):
        return bool(self._deleted) or any(
            self.row_mapping(row) != self.table_widget.item(row, 0).data(QtCore.Qt.ItemDataRole.UserRole)
            for row in range(self.table_widget.rowCount()))

    def update_controls(self):
        ready = self._loaded and self._pending is None
        self.table_widget.setEnabled(ready)
        self.add_button.setEnabled(ready)
        self.delete_button.setEnabled(ready and bool(self.table_widget.selectedItems()))
        self.save_button.setEnabled(ready)

    def append_row(self, mapping=None):
        row = self.table_widget.rowCount()
        blocker = QtCore.QSignalBlocker(self.table_widget)
        self.table_widget.insertRow(row)
        for column, field in enumerate(self.FIELDS):
            item = QtWidgets.QTableWidgetItem(mapping[field] if mapping else "")
            self.table_widget.setItem(row, column, item)
        self.table_widget.item(row, 0).setData(QtCore.Qt.ItemDataRole.UserRole, mapping)
        del blocker
        self.highlight_row(row)
        return row

    def highlight_row(self, row):
        original = self.table_widget.item(row, 0).data(QtCore.Qt.ItemDataRole.UserRole)
        blocker = QtCore.QSignalBlocker(self.table_widget)
        for column, field in enumerate(self.FIELDS):
            item = self.table_widget.item(row, column)
            changed = original is None or item.text() != original[field]
            item.setForeground(QtGui.QBrush(status_color("attention")) if changed else QtGui.QBrush())
        del blocker

    def sort_rows(self):
        blocker = QtCore.QSignalBlocker(self.table_widget)
        rows = [
            [self.table_widget.takeItem(row, column) for column in range(3)]
            for row in range(self.table_widget.rowCount())
        ]
        rows.sort(key=lambda items: (items[0].text().casefold(), items[1].text().casefold()))
        for row, items in enumerate(rows):
            for column, item in enumerate(items):
                self.table_widget.setItem(row, column, item)
        del blocker

    def cell_modified(self, item):
        self.highlight_row(item.row())
        self.status_label.setText("Unsaved changes.")
        self.update_controls()

    def add_row(self):
        row = self.append_row()
        self.table_widget.setCurrentCell(row, 0)
        self.table_widget.editItem(self.table_widget.item(row, 0))
        self.status_label.setText("Unsaved changes.")
        self.update_controls()

    def delete_rows(self):
        rows = sorted({item.row() for item in self.table_widget.selectedItems()}, reverse=True)
        for row in rows:
            original = self.table_widget.item(row, 0).data(QtCore.Qt.ItemDataRole.UserRole)
            if original:
                self._deleted.append(original)
            self.table_widget.removeRow(row)
        self.status_label.setText("Unsaved changes. Deletions take effect when saved.")
        self.update_controls()

    def refresh(self):
        if self._pending is None:
            self.send_request(self.GET)

    def send_request(self, action, row=None, mapping=None):
        request_id = "role_authorization_" + uuid4().hex
        self._pending = (request_id, action, row, mapping)
        self.status_label.setText("Loading mappings..." if action == self.GET else "Saving changes...")
        self.update_controls()
        self.__controller.request_role_field_mappings(
            request_id, action, None if mapping is None else [mapping])

    def save_changes(self):
        # Commit the active cell editor before collecting values.
        self.table_widget.setFocus()
        self._queue = [(self.DELETE, None, mapping) for mapping in self._deleted]
        for row in range(self.table_widget.rowCount()):
            mapping = self.row_mapping(row)
            if any(not mapping[field].strip() for field in self.FIELDS):
                self.status_label.setText(
                    "Row {}: Component, Action, and Role Fieldname are required.".format(row + 1))
                self._queue.clear()
                return
            original = self.table_widget.item(row, 0).data(QtCore.Qt.ItemDataRole.UserRole)
            if mapping != original:
                self._queue.append((self.UPDATE if original else self.CREATE, row, mapping))
        self.save_next()

    def save_next(self):
        if self._queue:
            self.send_request(*self._queue.pop(0))
        else:
            self.sort_rows()
            self.status_label.setText("Changes saved.")
            self.update_controls()

    @QtCore.pyqtSlot(str, str, bool, object)
    def received_response(self, request_id, action, success, payload):
        if self._pending is None or self._pending[:2] != (request_id, action):
            return
        _, _, row, mapping = self._pending
        self._pending = None
        if not success:
            self._queue.clear()
            self.status_label.setText("Request failed: {}. Unsaved changes have been retained.".format(payload))
            self.update_controls()
            return
        if action == self.GET:
            if self.has_changes():
                self.status_label.setText("Mappings retrieved. Unsaved changes have been retained.")
            else:
                self.table_widget.setRowCount(0)
                for received_mapping in payload:
                    self.append_row(received_mapping)
                self.sort_rows()
                self._loaded = True
                self.status_label.setText("{} mappings loaded.".format(len(payload)))
        elif action == self.DELETE:
            self._deleted.remove(mapping)
        else:
            if len(payload) != 1 or (action == self.UPDATE and payload[0]["id"] != mapping["id"]):
                self._queue.clear()
                self.status_label.setText("Invalid save response. Unsaved changes have been retained.")
                self.update_controls()
                return
            blocker = QtCore.QSignalBlocker(self.table_widget)
            for column, field in enumerate(self.FIELDS):
                self.table_widget.item(row, column).setText(payload[0][field])
            self.table_widget.item(row, 0).setData(QtCore.Qt.ItemDataRole.UserRole, payload[0])
            del blocker
            self.highlight_row(row)
        if action != self.GET:
            self.save_next()
        self.update_controls()
