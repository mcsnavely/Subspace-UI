# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import pytest
from PyQt6 import QtCore

from model.file_entries_model import FileEntriesModel
from view.custom_ui_components.admin.file_edit_dialog import FileEditDialog


@pytest.mark.parametrize("size,display", [
    (0, "0 B"), (1023, "1023 B"), (1024, "1.0 KB"), (1536, "1.5 KB"),
    (1024 ** 2, "1.0 MB"), (1024 ** 3, "1.0 GB"), (1024 ** 4, "1.0 TB"),
    (1024 ** 5, "1.0 PB"),
])
def test_shared_file_tables_format_display_but_keep_byte_edits(size, display):
    model = FileEntriesModel()
    model.replace_entries([{"id": 1, "path": "file", "type": "file", "size": size, "description": ""}])
    index = model.index(0, 2)
    assert index.data() == display
    assert index.data(QtCore.Qt.ItemDataRole.EditRole) == str(size)
    assert str(size) in index.data(QtCore.Qt.ItemDataRole.ToolTipRole)
    assert model.entries[0]["size"] == size
    assert model.setData(index, str(size))
    assert index.data() == display


def test_invalid_byte_edits_remain_visible_and_directories_have_no_size():
    model = FileEntriesModel()
    model.replace_entries([{"id": 1, "path": ".", "type": "directory", "size": None, "description": ""},
                           {"id": 2, "path": "file", "type": "file", "size": 1, "description": ""}])
    assert model.index(0, 2).data() == ""
    assert not model.setData(model.index(0, 2), "1024")
    assert model.setData(model.index(1, 2), "invalid")
    assert model.index(1, 2).data() == "invalid"


def test_new_file_dialog_displays_units_without_changing_byte_input(qtbot):
    dialog = FileEditDialog()
    qtbot.addWidget(dialog)
    dialog.path_input.setText("file")
    dialog.size_input.setText(str(1024 ** 2))
    assert dialog.size_label.text() == "1.0 MB"
    assert dialog.to_entry()["size"] == 1024 ** 2
    dialog.type_input.setCurrentText("directory")
    assert dialog.size_label.text() == ""
