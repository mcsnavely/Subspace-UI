# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json
from time import perf_counter
from unittest.mock import Mock

import pytest
from PyQt6 import QtCore, QtGui, QtWidgets

from controller.admin_controller import AdminController
from controller.data_transfer_objects.user_role_model import RoleBuilder
from controller.services.properties_service import PropertiesService
from tests.view.test_role_authorization_tab import MappingNetwork
from utils.file_catalog import validate_file_configuration
from view.custom_ui_components.admin.file_edit_dialog import FileEditDialog
from view.custom_ui_components.admin.role_edit_dialog import RoleEditDialog, RolePermissionGroup
from view.custom_ui_components.admin.tabs.files_tab_widget import FilesTab
from view.custom_ui_components.admin.tabs.user_roles_tab_widget import UserRolesTab


def encoded(value):
    return base64.b64encode(json.dumps(value).encode("utf-8")).decode("ascii")


def saved(configuration):
    return {**configuration, "id": 1, "entries": [
        {**entry, "id": entry.get("id") or index + 100}
        for index, entry in enumerate(configuration["entries"])]}


@pytest.fixture
def files(qtbot):
    network = MappingNetwork()
    controller = AdminController(PropertiesService(network))
    tabs = QtWidgets.QTabWidget()
    qtbot.addWidget(tabs)
    tab = FilesTab(tabs, controller)
    network.respond("File configuration not found.", code="NOT_FOUND")
    yield tab, controller, network


def scanned(root, path="file.txt", size=3, regex=""):
    return {"id": 0, "root": root, "excludeRegex": regex, "entries": [
        {"id": 0, "path": ".", "type": "directory", "size": None, "description": ""},
        {"id": 0, "path": path, "type": "file", "size": size, "description": ""}]}


@pytest.mark.parametrize("path,size", [("../escape", 1), ("/absolute", 1), ("file", -1), ("file", True)])
def test_catalog_rejects_invalid_metadata(path, size):
    with pytest.raises(ValueError):
        validate_file_configuration({"root": "/root", "excludeRegex": "", "entries": [
            {"path": path, "type": "file", "size": size, "description": ""}]})


def test_import_save_reload_edit_and_replace(files, monkeypatch):
    tab, controller, network = files
    root = "/server-only/does-not-exist-on-ui"
    tab.root_input.setText(root)
    tab.import_button.click()
    assert network.messages[-1]["targetAction"] == "SCAN_FILE_DIRECTORY"
    assert network.last_payload() == {"root": root, "excludeRegex": ""}
    assert tab.busy and tab.scanning
    network.respond(scanned(root, 'quoted "name".txt'))
    assert network.messages[-1]["targetAction"] == "SCAN_FILE_DIRECTORY"
    assert tab.import_preview and not tab.busy and tab.save_button.isEnabled()
    assert "Nothing has been saved" in tab.status_label.text()
    tab.save_button.click()
    create = network.messages[-1]
    assert create["targetAction"] == "CREATE_FILE_CONFIGURATION"
    assert create["targetKey"] == "FileComponent"
    catalog = network.last_payload()["configuration"]
    assert catalog["entries"][1]["size"] == 3
    network.respond({})
    assert network.messages[-1]["targetAction"] == "GET_FILE_CONFIGURATION"
    network.respond(saved(catalog))
    assert tab.save_button.isEnabled()
    tab.entries_model.setData(tab.entries_model.index(0, 3), "Root description")
    tab.entries_model.setData(tab.entries_model.index(1, 0), "renamed.txt")
    tab.entries_model.setData(tab.entries_model.index(1, 2), "7")
    tab.entries_model.setData(tab.entries_model.index(1, 3), 'Description with "quotes"')
    tab.save_button.click()
    assert network.messages[-1]["targetAction"] == "UPDATE_FILE_CONFIGURATION"
    edited = network.last_payload()["configuration"]
    assert edited["id"] == 1
    assert edited["entries"][1] == {
        "id": 101, "path": "renamed.txt", "type": "file", "size": 7, "description": 'Description with "quotes"'}
    network.respond({})
    network.respond(saved(edited))
    monkeypatch.setattr(QtWidgets.QMessageBox, "question", lambda *args: QtWidgets.QMessageBox.StandardButton.Yes)
    tab.import_button.click()
    assert network.messages[-1]["targetAction"] == "SCAN_FILE_DIRECTORY"
    network.respond(scanned(root, "new.txt", size=11))
    assert network.messages[-1]["targetAction"] == "SCAN_FILE_DIRECTORY"
    tab.save_button.click()
    assert network.messages[-1]["targetAction"] == "UPDATE_FILE_CONFIGURATION"
    replaced = network.last_payload()["configuration"]
    assert [entry["path"] for entry in replaced["entries"]] == [".", "new.txt"]
    assert all(entry["description"] == "" for entry in replaced["entries"])


@pytest.mark.parametrize("existing", [False, True])
def test_preview_edit_remove_and_add_are_local_until_submit(files, monkeypatch, existing):
    tab, controller, network = files
    if existing:
        tab.reload()
        network.respond(saved(scanned("/old/root")))
    monkeypatch.setattr(QtWidgets.QMessageBox, "question", lambda *args: QtWidgets.QMessageBox.StandardButton.Yes)
    tab.root_input.setText("/new/root")
    tab.import_button.click()
    count = len(network.messages)
    network.respond(scanned("/new/root", "remove.txt"))
    assert len(network.messages) == count
    assert not tab.save_entry_button.isEnabled()
    assert not tab.delete_configuration_button.isEnabled()
    tab.entries_model.setData(tab.entries_model.index(0, 3), "Reviewed root")
    tab.table.selectRow(1)
    assert tab.delete_entry_button.isEnabled()
    tab.delete_entry_button.click()
    assert tab.entries_model.rowCount() == 1
    assert len(network.messages) == count

    def accept(dialog):
        dialog.path_input.setText("added.txt")
        dialog.size_input.setText("9")
        dialog.description_input.setPlainText("Reviewed file")
        return QtWidgets.QDialog.DialogCode.Accepted
    monkeypatch.setattr(FileEditDialog, "exec", accept)
    tab.new_entry_button.click()
    assert len(network.messages) == count
    assert tab.entries_model.rowCount() == 2
    tab.save_button.click()
    assert network.messages[-1]["targetAction"] == (
        "UPDATE_FILE_CONFIGURATION" if existing else "CREATE_FILE_CONFIGURATION")
    submitted = network.last_payload()["configuration"]
    assert submitted["entries"] == [
        {"id": 0, "path": ".", "type": "directory", "size": None, "description": "Reviewed root"},
        {"id": 0, "path": "added.txt", "type": "file", "size": 9, "description": "Reviewed file"}]
    network.respond("Storage unavailable", code="INTERNAL_ERROR")
    assert tab.import_preview and tab.save_button.isEnabled()
    assert tab.configuration() == submitted


def test_reload_cancel_keeps_unsaved_preview(files, monkeypatch):
    tab, controller, network = files
    tab.import_completed(True, "", scanned("/server/root"))
    count = len(network.messages)
    monkeypatch.setattr(QtWidgets.QMessageBox, "question", lambda *args: QtWidgets.QMessageBox.StandardButton.No)
    tab.reload_button.click()
    assert tab.import_preview
    assert len(network.messages) == count


def test_large_preview_load_keeps_event_loop_responsive(files, qtbot):
    tab, controller, network = files
    entries = [{"id": 0, "path": f"directory/file-{row}.txt", "type": "file",
                "size": row, "description": ""} for row in range(100000)]
    configuration = {"id": 0, "root": "/server/root", "excludeRegex": "", "entries": entries}
    tab.window().resize(900, 700)
    tab.window().show()
    qtbot.waitExposed(tab.window())
    qtbot.wait(10)
    count = len(network.messages)
    heartbeat = []
    start = perf_counter()
    QtCore.QTimer.singleShot(0, lambda: heartbeat.append(perf_counter() - start))
    tab.import_completed(True, "", configuration)
    elapsed = perf_counter() - start
    qtbot.waitUntil(lambda: bool(heartbeat))
    assert elapsed < 0.5, f"100,000-row preview blocked for {elapsed:.3f}s"
    assert heartbeat[0] < 0.5, f"UI heartbeat delayed {heartbeat[0]:.3f}s"
    assert tab.entries_model.rowCount() == 100000
    assert tab.entries_model.index(99999, 0).data() == "directory/file-99999.txt"
    assert len(network.messages) == count
    assert tab.import_preview and tab.save_button.isEnabled()
    tab.entries_model.setData(tab.entries_model.index(99999, 3), "Edited")
    assert entries[-1]["description"] == ""
    assert tab.entries_model.index(99999, 3).data() == "Edited"


def test_import_failure_preserves_edits(files, tmp_path, monkeypatch):
    tab, controller, network = files
    catalog = {"root": str(tmp_path), "excludeRegex": "", "entries": [
        {"path": ".", "type": "directory", "size": None, "description": "Keep description"}]}
    tab.populate(catalog)
    monkeypatch.setattr(QtWidgets.QMessageBox, "question", lambda *args: QtWidgets.QMessageBox.StandardButton.Yes)
    tab.root_input.setText(str(tmp_path / "missing"))
    count = len(network.messages)
    tab.import_button.click()
    network.respond("Server directory scan failed: missing", code="BAD_REQUEST")
    assert "Import failed" in tab.status_label.text()
    assert len(network.messages) == count + 1
    assert tab.entries_model.rowCount() == 1
    assert tab.entries_model.index(0, 3).data() == "Keep description"
    assert tab.import_button.isEnabled()
    tab.exclude_input.setText("[")
    tab.import_button.click()
    network.respond("Invalid exclude regex", code="BAD_REQUEST")
    assert "Import failed" in tab.status_label.text()
    assert len(network.messages) == count + 2


def test_replace_cancel_preserves_catalog(files, tmp_path, monkeypatch):
    tab, controller, network = files
    catalog = {"root": str(tmp_path), "excludeRegex": "", "entries": [
        {"path": ".", "type": "directory", "size": None, "description": "Keep"}]}
    tab.populate(catalog)
    monkeypatch.setattr(QtWidgets.QMessageBox, "question", lambda *args: QtWidgets.QMessageBox.StandardButton.No)
    count = len(network.messages)
    tab.import_button.click()
    assert tab.configuration() == dict(catalog, id=0)
    assert not tab.scanning
    assert len(network.messages) == count


def test_invalid_edits_are_not_sent(files):
    tab, controller, network = files
    catalog = {"root": "/root", "excludeRegex": "", "entries": [
        {"path": "file", "type": "file", "size": 3, "description": ""}]}
    tab.populate(catalog)
    tab.entries_model.setData(tab.entries_model.index(0, 2), "not a number")
    count = len(network.messages)
    tab.save_button.click()
    assert "Cannot save" in tab.status_label.text()
    assert len(network.messages) == count
    tab.entries_model.setData(tab.entries_model.index(0, 2), "3")
    tab.entries_model.setData(tab.entries_model.index(0, 0), "../escape")
    tab.save_button.click()
    assert "Cannot save" in tab.status_label.text()
    assert len(network.messages) == count


def test_timeout_requires_reload_before_retry(files):
    tab, controller, network = files
    tab.save_button.click()
    tab.request_timer.setInterval(1)
    tab.request_timed_out()
    assert "Save status is unknown" in tab.status_label.text()
    assert not tab.save_button.isEnabled()
    assert not tab.import_button.isEnabled()
    assert tab.reload_button.isEnabled()
    tab.reload_button.click()
    network.respond("Not found", code="NOT_FOUND")
    assert tab.save_button.isEnabled()


def test_initial_load_failure_prevents_overwriting_existing_configuration(qtbot):
    network = MappingNetwork()
    controller = AdminController(PropertiesService(network))
    tabs = QtWidgets.QTabWidget()
    qtbot.addWidget(tabs)
    tab = FilesTab(tabs, controller)
    network.respond("Access denied", code="DENIED")
    assert not tab.save_button.isEnabled()
    assert not tab.import_button.isEnabled()
    assert tab.reload_button.isEnabled()


def test_scan_uses_java_regex_without_local_validation(files):
    tab, controller, network = files
    root = "/server-only/root"
    regex = r"\Qignore.me\E"
    tab.root_input.setText(root)
    tab.exclude_input.setText(regex)
    tab.import_button.click()
    assert network.last_payload() == {"root": root, "excludeRegex": regex}
    network.respond(scanned(root, regex=regex))
    assert network.messages[-1]["targetAction"] == "SCAN_FILE_DIRECTORY"
    tab.save_button.click()
    assert network.messages[-1]["targetAction"] == "CREATE_FILE_CONFIGURATION"
    assert network.last_payload()["configuration"]["excludeRegex"] == regex


def test_files_help_opens_without_catalog_access(files, qtbot):
    tab, _, network = files
    tab.reload_button.click()
    network.respond("Access denied", code="DENIED")
    tab.window().show()
    assert not tab.import_button.isEnabled()
    request_count = len(network.messages)
    qtbot.mouseClick(tab.help_button, QtCore.Qt.MouseButton.LeftButton)
    dialog = QtWidgets.QApplication.activeModalWidget()
    assert isinstance(dialog, QtWidgets.QDialog)
    assert dialog.screen().availableGeometry().contains(dialog.frameGeometry())
    buttons = dialog.findChild(QtWidgets.QDialogButtonBox)
    with qtbot.waitSignal(dialog.finished):
        qtbot.mouseClick(buttons.button(QtWidgets.QDialogButtonBox.StandardButton.Close), QtCore.Qt.MouseButton.LeftButton)
    assert len(network.messages) == request_count


def test_files_help_button_stays_compact_and_round_when_wrapped(files, qtbot):
    tab, _, _ = files
    window = tab.window()
    window.show()
    for width in (900, 360):
        window.resize(width, 800)
        qtbot.waitUntil(lambda: (tab.help_button.y() > tab.import_button.y()) == (width == 360))
        button = tab.help_button
        assert button.width() == button.height()
        assert 4 <= button.height() - button.fontMetrics().height() <= 8
        image = tab.grab(button.geometry()).toImage()
        fill = image.pixelColor(image.width() // 5, image.height() // 2)
        assert fill.red() >= 130 and fill.green() - fill.red() >= 24 and fill.blue() > fill.green()
        assert all(image.pixelColor(x, y) != fill for x in (0, image.width() - 1)
                   for y in (0, image.height() - 1))


@pytest.mark.parametrize("code", ["NOT_AUTHORIZED", "BAD_REQUEST", "INTERNAL_ERROR"])
def test_server_scan_errors_preserve_metadata_and_never_save(files, code):
    tab, controller, network = files
    original = scanned("/server/root")
    original["entries"][1]["description"] = "Keep"
    tab.populate(original)
    count = len(network.messages)
    tab.controller.scan_file_directory("/server/root", "")
    network.respond("Scan denied or failed", code=code)
    assert len(network.messages) == count + 1
    assert "Import failed" in tab.status_label.text()
    assert tab.entries_model.index(1, 3).data() == "Keep"


def test_scan_timeout_ignores_late_result(files):
    tab, controller, network = files
    tab.root_input.setText("/server/root")
    tab.import_button.click()
    scan_request = network.messages[-1]
    tab.request_timed_out()
    assert "Server scan timed out" in tab.status_label.text()
    assert not tab.scanning and not tab.loaded
    count = len(network.messages)
    network.respond(scanned("/server/root"), request=scan_request)
    assert len(network.messages) == count
    assert tab.entries_model.rowCount() == 0


@pytest.mark.parametrize("entries", [[], [
    {"id": 0, "path": "../escape", "type": "file", "size": 1, "description": ""}
]])
def test_malformed_scan_result_does_not_replace_catalog(files, monkeypatch, entries):
    tab, controller, network = files
    original = saved(scanned("/server/root"))
    tab.reload_button.click()
    network.respond(original)
    monkeypatch.setattr(QtWidgets.QMessageBox, "question", lambda *args: QtWidgets.QMessageBox.StandardButton.Yes)
    tab.import_button.click()
    count = len(network.messages)
    network.respond({"id": 0, "root": "/server/root", "excludeRegex": "", "entries": entries})
    assert "Import failed" in tab.status_label.text()
    assert tab.configuration() == original
    assert not tab.import_preview
    assert len(network.messages) == count


def test_transfer_settings_save_does_not_confirm_invalid_server_response(files, qtbot):
    tab, _, network = files
    review = tab.upload_review
    review.staging_input.setText("/server/staging")
    review.settings_button.click()
    qtbot.waitUntil(lambda: network.messages[-1]["targetAction"] == "UPDATE_FILE_TRANSFER_SETTINGS")
    network.respond({"stagingRoot": "/canonical/staging", "chunkSize": "65536"})
    qtbot.waitUntil(lambda: review.worker is None)
    assert review.status.text() == "Could not save transfer settings: The server returned invalid transfer settings."
    assert review.staging_input.text() == "/server/staging"
    assert review.settings_button.isEnabled()


def test_errors_allow_retry_and_do_not_report_success(files):
    tab, controller, network = files
    tab.save_button.click()
    network.respond("Permission denied", code="DENIED")
    assert "Save failed" in tab.status_label.text()
    assert tab.save_button.isEnabled()
    tab.reload_button.click()
    network.respond("Could not load", code="ERROR")
    assert "Could not load file configuration" in tab.status_label.text()
    files_service = Mock()
    files_service.send_action.side_effect = OSError("Disconnected")
    disconnected = AdminController(PropertiesService(network), files_service)
    errors = []
    disconnected.file_configuration_received.connect(lambda success, error, data: errors.append(error))
    disconnected.get_file_configuration()
    assert errors == ["Disconnected"]


def test_invalid_saved_catalog_does_not_replace_ui(files):
    tab, controller, network = files
    tab.reload_button.click()
    network.respond(saved({"root": "/tmp", "excludeRegex": "", "entries": [
        {"path": "../escape", "type": "file", "size": 1, "description": ""}]}))
    assert "Could not load" in tab.status_label.text()
    assert tab.entries_model.rowCount() == 0


def test_individual_entry_buttons_use_crud_api(files, monkeypatch):
    tab, controller, network = files
    tab.reload()
    catalog = saved({"root": "/root", "excludeRegex": "", "entries": [
        {"path": "file", "type": "file", "size": 3, "description": ""}]})
    network.respond(catalog)
    tab.table.selectRow(0)
    tab.entries_model.setData(tab.entries_model.index(0, 3), "Edited")
    tab.save_entry_button.click()
    assert network.messages[-1]["targetAction"] == "UPDATE_FILE_ENTRY"
    entry = network.last_payload()["entry"]
    assert entry["id"] == 100 and entry["description"] == "Edited"
    network.respond(entry)
    catalog["entries"][0] = entry
    network.respond(catalog)

    def accept(dialog):
        dialog.path_input.setText("new")
        dialog.size_input.setText("6")
        dialog.description_input.setPlainText("New description")
        return QtWidgets.QDialog.DialogCode.Accepted
    monkeypatch.setattr(FileEditDialog, "exec", accept)
    tab.new_entry_button.click()
    assert network.messages[-1]["targetAction"] == "CREATE_FILE_ENTRY"
    assert network.last_payload()["entry"] == {
        "id": 0, "path": "new", "type": "file", "size": 6, "description": "New description"}
    new_entry = dict(network.last_payload()["entry"], id=101)
    network.respond(new_entry)
    catalog["entries"].append(new_entry)
    network.respond(catalog)

    monkeypatch.setattr(QtWidgets.QMessageBox, "question", lambda *args: QtWidgets.QMessageBox.StandardButton.Yes)
    tab.table.selectRow(1)
    tab.delete_entry_button.click()
    assert network.messages[-1]["targetAction"] == "DELETE_FILE_ENTRY"
    assert network.last_payload() == {"id": 101}
    network.respond({})
    catalog["entries"].pop()
    network.respond(catalog)
    tab.delete_configuration_button.click()
    assert network.messages[-1]["targetAction"] == "DELETE_FILE_CONFIGURATION"
    network.respond({})
    network.respond("File configuration not found.", code="NOT_FOUND")
    assert tab.entries_model.rowCount() == 0
    assert not tab.new_entry_button.isEnabled()
    assert not tab.delete_configuration_button.isEnabled()
    assert tab.import_button.isEnabled()


def test_missing_entries_are_gray_and_compact_reloads_only_when_needed(files, monkeypatch):
    tab, controller, network = files
    assert not tab.compact_button.isEnabled()
    tab.reload()
    catalog = saved({"root": "/root", "excludeRegex": "", "entries": [
        {"path": "missing.txt", "type": "file", "size": 3, "description": "", "exists": False},
        {"path": "present.txt", "type": "file", "size": 4, "description": "", "exists": True}]})
    network.respond(catalog)

    missing_color = tab.entries_model.index(0, 0).data(QtCore.Qt.ItemDataRole.ForegroundRole).color()
    present_color = tab.entries_model.index(1, 0).data(QtCore.Qt.ItemDataRole.ForegroundRole)
    assert missing_color == QtGui.QColor("#808080")
    assert present_color is None
    assert "Missing from the server filesystem" in tab.entries_model.index(0, 0).data(QtCore.Qt.ItemDataRole.ToolTipRole)
    assert tab.compact_button.isEnabled()
    tab.entries_model.setData(tab.entries_model.index(0, 0), "renamed.txt")
    assert not tab.compact_button.isEnabled()
    tab.reload_button.click()
    network.respond(catalog)
    assert tab.compact_button.isEnabled()

    monkeypatch.setattr(QtWidgets.QMessageBox, "question", lambda *args: QtWidgets.QMessageBox.StandardButton.Yes)
    tab.compact_button.click()
    assert network.messages[-1]["targetAction"] == "COMPACT_FILE_ENTRIES"
    assert network.messages[-1]["payload"] == ""
    network.respond(1)
    assert "Compacted 1 missing entries" in tab.status_label.text()
    assert network.messages[-1]["targetAction"] == "GET_FILE_CONFIGURATION"
    network.respond(saved({"root": "/root", "excludeRegex": "", "entries": [
        {"path": "present.txt", "type": "file", "size": 4, "description": "", "exists": True}]}))
    assert not tab.compact_button.isEnabled()


def test_compaction_failure_is_reported_and_keeps_missing_entries(files, monkeypatch):
    tab, controller, network = files
    tab.reload()
    network.respond(saved({"root": "/root", "excludeRegex": "", "entries": [
        {"path": "missing.txt", "type": "file", "size": 3, "description": "", "exists": False}]}))
    monkeypatch.setattr(QtWidgets.QMessageBox, "question", lambda *args: QtWidgets.QMessageBox.StandardButton.Yes)

    tab.compact_button.click()
    network.respond("Unable to inspect server filesystem", code="BAD_REQUEST")

    assert tab.status_label.text().startswith("Compaction failed:")
    assert tab.compact_button.isEnabled()


def test_individual_save_warns_before_discarding_other_changes(files, monkeypatch):
    tab, controller, network = files
    tab.reload()
    network.respond(saved({"root": "/root", "excludeRegex": "", "entries": [
        {"path": "file", "type": "file", "size": 3, "description": ""}]}))
    tab.root_input.setText("/changed")
    tab.table.selectRow(0)
    monkeypatch.setattr(QtWidgets.QMessageBox, "question", lambda *args: QtWidgets.QMessageBox.StandardButton.No)
    count = len(network.messages)
    tab.save_entry_button.click()
    assert len(network.messages) == count
    assert tab.root_input.text() == "/changed"


def test_late_responses_do_not_overwrite_newer_request(files):
    tab, controller, network = files
    tab.save_button.click()
    old_save = network.messages[-1]
    tab.request_timed_out()
    tab.reload()
    read = network.messages[-1]
    network.respond({}, request=old_save)
    assert network.messages[-1] == read
    assert not tab.loaded
    network.respond("not found", code="NOT_FOUND", request=read)
    assert tab.loaded
    assert not controller.has_file_configuration


def test_file_dialog_validation_and_directory_description(qtbot):
    dialog = FileEditDialog()
    qtbot.addWidget(dialog)
    dialog.path_input.setText("../outside")
    dialog.validate_and_accept()
    assert dialog.result() != QtWidgets.QDialog.DialogCode.Accepted
    assert dialog.error_label.text()
    dialog.path_input.setText("directory")
    dialog.type_input.setCurrentText("directory")
    dialog.description_input.setPlainText("Description")
    dialog.validate_and_accept()
    assert dialog.result() == QtWidgets.QDialog.DialogCode.Accepted
    assert dialog.to_entry() == {
        "id": 0, "path": "directory", "type": "directory", "size": None, "description": "Description"}


def test_file_permissions_role_round_trip(qtbot):
    network = MappingNetwork()
    controller = AdminController(PropertiesService(network))
    role = (RoleBuilder().with_id("8").with_name("Files role").upload_files(True).download_files(True)
            .view_files(True).view_users(True).chat_rooms(True).six_degrees(True).build())
    controller.add_role(role)
    stored = json.loads(base64.b64decode(network.last_payload()["properties"][0]["value"]))
    assert all(stored[key] is True for key in (
        "uploadFiles", "downloadFiles", "viewFiles", "viewUsers", "chatRooms", "sixDegrees"))
    controller.get_roles()
    network.respond({"properties": [{"id": 8, "name": role.name, "value": encoded(stored)}]})
    loaded = controller.roles_model.contents["8"]
    dialog = RoleEditDialog({}, loaded)
    qtbot.addWidget(dialog)
    assert dialog.upload_files_checkbox.isChecked()
    assert dialog.download_files_checkbox.isChecked()
    assert dialog.view_files_checkbox.isChecked()
    assert dialog.view_users_checkbox.isChecked()
    assert dialog.chat_rooms_checkbox.isChecked()
    assert dialog.six_degrees_checkbox.isChecked()
    dialog.upload_files_checkbox.setChecked(False)
    controller.update_role(dialog.to_role())
    stored = json.loads(base64.b64decode(network.last_payload()["properties"][0]["value"]))
    assert stored["uploadFiles"] is False
    assert stored["downloadFiles"] is True and stored["viewFiles"] is True
    assert all(stored[key] is True for key in ("viewUsers", "chatRooms", "sixDegrees"))
    tabs = QtWidgets.QTabWidget()
    qtbot.addWidget(tabs)
    tab = UserRolesTab(tabs, controller)
    tab.roles_change()
    assert tab.view_files_checkbox.isChecked() and not tab.view_files_checkbox.isEnabled()
    assert tab.view_users_checkbox.isChecked() and not tab.view_users_checkbox.isEnabled()
    assert tab.chat_rooms_checkbox.isChecked() and not tab.chat_rooms_checkbox.isEnabled()
    assert tab.six_degrees_checkbox.isChecked() and not tab.six_degrees_checkbox.isEnabled()
    assert {group.heading.text() for group in tab.findChildren(RolePermissionGroup)} >= {
        "Administration", "Properties", "Feeds", "Messages", "Users", "Chat Rooms", "Files"}
    controller.received_roles_response(json.dumps({
        "payload": encoded({"properties": [{"id": 8, "name": role.name, "value": encoded({})}]})}))
    assert not tab.upload_files_checkbox.isChecked()
    assert not tab.download_files_checkbox.isChecked()
    assert not tab.view_files_checkbox.isChecked()
    assert not tab.view_users_checkbox.isChecked()
    assert not tab.chat_rooms_checkbox.isChecked()
    assert not tab.six_degrees_checkbox.isChecked()
    assert RoleBuilder().upload_files(None).download_files(None).view_files(None).build().viewFiles is False
