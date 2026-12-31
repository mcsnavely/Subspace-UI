# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtCore, QtGui
from utils.byte_size import format_byte_size


class FileEntriesModel(QtCore.QAbstractTableModel):
    HEADERS = ("Relative path / filename", "Type", "Size", "Description")
    FIELDS = ("path", "type", "size", "description")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.entries = []

    def rowCount(self, parent=QtCore.QModelIndex()):
        return 0 if parent.isValid() else len(self.entries)

    def columnCount(self, parent=QtCore.QModelIndex()):
        return 0 if parent.isValid() else len(self.FIELDS)

    def headerData(self, section, orientation, role=QtCore.Qt.ItemDataRole.DisplayRole):
        if role == QtCore.Qt.ItemDataRole.DisplayRole:
            return self.HEADERS[section] if orientation == QtCore.Qt.Orientation.Horizontal else str(section + 1)
        return None

    def data(self, index, role=QtCore.Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        entry = self.entries[index.row()]
        if role == QtCore.Qt.ItemDataRole.UserRole:
            return entry.get("id")
        if role == QtCore.Qt.ItemDataRole.ForegroundRole and not entry.get("exists", True):
            return QtGui.QBrush(QtGui.QColor("#808080"))
        if role == QtCore.Qt.ItemDataRole.ToolTipRole and not entry.get("exists", True):
            return "Missing from the server filesystem. Use Compact to remove its catalog metadata."
        if index.column() == 2 and role == QtCore.Qt.ItemDataRole.ToolTipRole and entry["size"] is not None:
            return f"{entry['size']} bytes; edit in bytes."
        if role in (QtCore.Qt.ItemDataRole.DisplayRole, QtCore.Qt.ItemDataRole.EditRole):
            value = entry[self.FIELDS[index.column()]]
            if index.column() == 2 and role == QtCore.Qt.ItemDataRole.DisplayRole and value is not None:
                try:
                    size = int(value)
                except (ValueError, TypeError):
                    return str(value)
                return format_byte_size(size) or str(value)
            return "" if value is None else str(value)
        return None

    def flags(self, index):
        flags = super().flags(index)
        if index.isValid() and index.column() != 1 and not (
                index.column() == 2 and self.entries[index.row()]["type"] == "directory"):
            flags |= QtCore.Qt.ItemFlag.ItemIsEditable
        return flags

    def setData(self, index, value, role=QtCore.Qt.ItemDataRole.EditRole):
        if role != QtCore.Qt.ItemDataRole.EditRole or not self.flags(index) & QtCore.Qt.ItemFlag.ItemIsEditable:
            return False
        # Copy only an edited row so the saved/received snapshot remains immutable.
        entry = dict(self.entries[index.row()])
        if self.FIELDS[index.column()] == "path" and entry.get("path") != str(value):
            entry["exists"] = True
        entry[self.FIELDS[index.column()]] = str(value)
        self.entries[index.row()] = entry
        self.dataChanged.emit(index, index, [
            QtCore.Qt.ItemDataRole.DisplayRole, QtCore.Qt.ItemDataRole.EditRole,
            QtCore.Qt.ItemDataRole.ForegroundRole, QtCore.Qt.ItemDataRole.ToolTipRole])
        return True

    @property
    def missing_count(self):
        return sum(not entry.get("exists", True) for entry in self.entries)

    def replace_entries(self, entries):
        self.beginResetModel()
        self.entries = list(entries)
        self.endResetModel()

    def append_entry(self, entry):
        row = len(self.entries)
        self.beginInsertRows(QtCore.QModelIndex(), row, row)
        self.entries.append(entry)
        self.endInsertRows()

    def removeRows(self, row, count, parent=QtCore.QModelIndex()):
        if parent.isValid() or row < 0 or count <= 0 or row + count > len(self.entries):
            return False
        self.beginRemoveRows(parent, row, row + count - 1)
        del self.entries[row:row + count]
        self.endRemoveRows()
        return True
