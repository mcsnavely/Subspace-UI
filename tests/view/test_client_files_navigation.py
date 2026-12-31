# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PyQt6 import QtCore

from model.available_services_model import AvailableServicesModel
from model.network_status_model import NetworkStatusModel
from view.custom_ui_components.remote_client.views.files_view import FilesView


@pytest.fixture
def files_view(qtbot, monkeypatch):
    network = NetworkStatusModel()
    network.connected = True
    services = AvailableServicesModel()
    services.contents = {"availableServices": [
        {"componentName": "FileComponent", "targetAction": "BEGIN_FILE_DOWNLOAD"},
        {"componentName": "FileComponent", "targetAction": "BEGIN_FILE_UPLOAD"}]}
    session = SimpleNamespace(network=Mock(), network_status_model=network, available_services_model=services)
    monkeypatch.setattr(
        "view.custom_ui_components.remote_client.views.base_view.SessionFactory.instance",
        Mock(return_value=Mock(get_session=Mock(return_value=session))))
    view = FilesView("session", Mock())
    qtbot.addWidget(view)
    view.resize(800, 500)
    view.show()
    return view


def entry(path, kind="directory", id_=1):
    return {"id": id_, "path": path, "type": kind,
            "size": 1536 if kind == "file" else None, "description": "Description of " + path}


def paths(view):
    return [item["path"] for item in view.model.entries]


def open_directory(view, path, qtbot):
    row = paths(view).index(path)
    index = view.model.index(row, 0)
    view.table.scrollTo(index)
    qtbot.mouseClick(view.table.viewport(), QtCore.Qt.MouseButton.LeftButton, pos=view.table.visualRect(index).center())
    qtbot.mouseDClick(view.table.viewport(), QtCore.Qt.MouseButton.LeftButton, pos=view.table.visualRect(index).center())


def test_double_click_displays_only_direct_children_and_up_restores_parent(files_view, qtbot):
    view = files_view
    view.show_entries([entry("."), entry("folder"), entry("folder/nested"),
                       entry("folder/nested/file.txt", "file", 7),
                       entry("folder/sibling.txt", "file", 8), entry("root.txt", "file", 9)])
    assert paths(view) == ["folder", "root.txt"]
    assert view.directory_label.text() == "/" and not view.up_button.isEnabled()
    view.table.selectRow(0)
    assert not view.download_button.isEnabled()
    open_directory(view, "folder", qtbot)
    assert paths(view) == ["folder/nested", "folder/sibling.txt"]
    assert view.directory_label.text() == "/folder"
    assert view.model.index(1, 0).data() == "sibling.txt"
    assert view.model.index(1, 2).data() == "1.5 KB"
    assert view.model.index(1, 3).data() == "Description of folder/sibling.txt"
    open_directory(view, "folder/nested", qtbot)
    assert paths(view) == ["folder/nested/file.txt"]
    view.table.selectRow(0)
    assert view.download_button.isEnabled()
    open_directory(view, "folder/nested/file.txt", qtbot)
    assert view.current_directory == "folder/nested"
    qtbot.mouseClick(view.up_button, QtCore.Qt.MouseButton.LeftButton)
    assert paths(view) == ["folder/nested", "folder/sibling.txt"]
    qtbot.mouseClick(view.up_button, QtCore.Qt.MouseButton.LeftButton)
    assert paths(view) == ["folder", "root.txt"]
    assert not view.download_button.isEnabled()


def test_empty_and_missing_parent_directories_and_refresh(files_view, qtbot):
    view = files_view
    catalog = [entry("empty"), entry("missing/parent/file", "file")]
    view.show_entries(catalog)
    assert paths(view) == ["empty", "missing"]
    open_directory(view, "empty", qtbot)
    assert paths(view) == [] and view.up_button.isEnabled()
    view.show_entries(catalog)
    assert view.current_directory == "empty"
    view.go_up()
    open_directory(view, "missing", qtbot)
    assert paths(view) == ["missing/parent"]
    open_directory(view, "missing/parent", qtbot)
    assert paths(view) == ["missing/parent/file"]
    view.show_entries([])
    assert view.current_directory == "." and paths(view) == []


def test_navigation_disabled_during_transfer_and_download_keeps_entry_id(files_view, qtbot, monkeypatch):
    view = files_view
    view.show_entries([entry("folder"), entry("folder/file", "file", 42)])
    view.worker = Mock()
    view.open_directory(view.model.index(0, 0))
    assert view.current_directory == "."
    view.worker = None
    open_directory(view, "folder", qtbot)
    view.table.selectRow(0)
    monkeypatch.setattr(
        "view.custom_ui_components.remote_client.views.files_view.load_config",
        lambda: SimpleNamespace(download_path="/downloads"))
    transfer = Mock(return_value="Downloaded")
    monkeypatch.setattr("view.custom_ui_components.remote_client.views.files_view.transfer_file", transfer)
    task = SimpleNamespace(cancelled=Mock(), progress=Mock())
    monkeypatch.setattr(view, "start_task", lambda operation, success: success(operation(task)))
    view.download()
    assert transfer.call_args.args[3] == 42
    assert paths(view) == ["folder/file"]
