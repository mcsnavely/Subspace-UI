# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json
from threading import Thread
from unittest.mock import Mock

import pytest
from PyQt6 import QtCore, QtWidgets

from controller.admin_controller import AdminController
from utils.color_scheme import status_color
from controller.services.properties_service import PropertiesService
from view.custom_ui_components.admin.admin_main_ui import UiAdminWindow
from view.custom_ui_components.admin.tabs.role_authorization_tab_widget import RoleAuthorizationTab


MAPPING = dict(id=17, component="AdminComponent", action="GET_ALL_PROPERTIES", fieldName="viewProps")


class MappingNetwork:
    def __init__(self):
        self.listeners = []
        self.messages = []

    def add_message_listener(self, matcher, callback):
        self.listeners.append((matcher, callback))

    def send_bytes(self, message):
        self.messages.append(json.loads(message))

    def respond(self, payload, code="OK", encoded=True, request=None):
        request = request or self.messages[-1]
        if not isinstance(payload, str):
            payload = json.dumps(payload)
        if encoded:
            payload = base64.b64encode(payload.encode("utf-8")).decode("utf-8")
        response = json.dumps(dict(requestId=request["requestId"], targetAction=request["targetAction"],
                                   responseCode=code, payload=payload))
        for matcher, callback in self.listeners:
            if matcher.matches(response):
                callback(response)

    def last_payload(self):
        return json.loads(base64.b64decode(self.messages[-1]["payload"]))


@pytest.fixture
def admin(qtbot):
    network = MappingNetwork()
    controller = AdminController(PropertiesService(network))
    window = UiAdminWindow(controller, Mock())
    qtbot.addWidget(window)
    tab = window.tab_widget.widget(1)
    return window, tab, network


def load(admin, mappings=None):
    window, tab, network = admin
    window.tab_widget.setCurrentIndex(1)
    network.respond([MAPPING] if mappings is None else mappings)
    return tab, network


def test_admin_tables_have_matching_compact_minimum_heights(admin, qtbot):
    window, authorization, _ = admin
    properties = window.tab_widget.widget(2)
    tables = (authorization.table_widget, properties.table_widget)
    assert tables[0].minimumHeight() == tables[1].minimumHeight()
    for table in tables:
        expected = (table.horizontalHeader().sizeHint().height()
                    + table.fontMetrics().height() + 4
                    + 2 * table.frameWidth()
                    + table.horizontalScrollBar().sizeHint().height())
        assert table.minimumHeight() == expected
        table.setRowCount(6)
        table.setColumnWidth(0, 2000)
        window.tab_widget.setCurrentWidget(table.parentWidget())
        window.show()
        qtbot.waitExposed(window)
        qtbot.waitUntil(lambda: window.minimumHeight() == window.minimumSizeHint().height())
        window.resize(700, 1)
        QtWidgets.QApplication.processEvents()
        assert table.minimumHeight() <= table.height() <= table.minimumHeight() + 2
        assert table.viewport().height() >= table.fontMetrics().height()
        assert table.verticalScrollBar().maximum() > 0


@pytest.mark.parametrize("tab_index", [1, 2])
def test_tables_shrink_to_minimum_with_all_active_tab_controls_visible(admin, qtbot, tab_index):
    window, authorization, _ = admin
    load(admin, [])
    page = window.tab_widget.widget(tab_index)
    table = page.table_widget
    if page is authorization:
        page.status_label.setText("Changes saved.")
    window.tab_widget.setCurrentIndex(tab_index)
    window.resize(700, 900)
    window.show()
    qtbot.waitExposed(window)
    qtbot.wait(20)
    tall_height = table.height()
    window.resize(700, 500)
    qtbot.waitUntil(lambda: window.height() == 500)
    assert table.minimumHeight() < table.height() < tall_height
    window.resize(700, 1)
    qtbot.waitUntil(lambda: table.height() <= table.minimumHeight() + 2)
    assert table.height() >= table.minimumHeight()
    for control in page.findChildren((QtWidgets.QPushButton, QtWidgets.QLabel)):
        if control.isVisible():
            rect = QtCore.QRect(control.mapTo(page, QtCore.QPoint()), control.size())
            assert page.rect().contains(rect)
    qtbot.wait(20)
    compact_minimum = window.minimumHeight()
    window.tab_widget.setCurrentIndex(6)
    qtbot.waitUntil(lambda: window.minimumHeight() > compact_minimum)
    window.tab_widget.setCurrentIndex(tab_index)
    qtbot.waitUntil(lambda: window.minimumHeight() == window.minimumSizeHint().height())
    window.resize(700, 900)
    qtbot.waitUntil(lambda: table.height() == tall_height)


def test_empty_admin_tabs_have_valid_minimum_size(qtbot):
    from view.custom_ui_components.admin.admin_main_ui import AdminTabWidget

    tabs = AdminTabWidget(None)
    qtbot.addWidget(tabs)
    assert tabs.minimumSizeHint().height() >= 0


def test_tab_order_and_fetch_on_each_selection(admin):
    window, tab, network = admin
    tabs = window.tab_widget
    assert [tabs.tabText(index) for index in range(tabs.count())] == [
        "System", "Role Authorization", "Properties", "Plug-ins", "Users", "User Roles", "Files"]
    assert not any(message["targetAction"] == tab.GET for message in network.messages)
    tabs.setCurrentIndex(1)
    assert network.messages[-1]["targetAction"] == tab.GET
    assert network.messages[-1]["targetKey"] == "AdminComponent"
    assert base64.b64decode(network.messages[-1]["payload"]) == b""
    network.respond([MAPPING])
    table = tab.table_widget
    assert table.columnCount() == 3
    assert [table.horizontalHeaderItem(column).text() for column in range(3)] == [
        "Component", "Action", "Role Fieldname"]
    assert [table.item(0, column).text() for column in range(3)] == [
        MAPPING[field] for field in tab.FIELDS]
    assert not tab.has_changes()
    tabs.setCurrentIndex(0)
    tabs.setCurrentIndex(1)
    network.respond([])
    assert table.rowCount() == 0


def test_mappings_sorted_by_component_then_action(admin):
    mappings = [
        dict(MAPPING, id=1, component="ChatComponent", action="SEND"),
        dict(MAPPING, id=2, component="AdminComponent", action="UPDATE"),
        dict(MAPPING, id=3, component="ChatComponent", action="GET"),
        dict(MAPPING, id=4, component="AdminComponent", action="CREATE"),
    ]
    tab, _ = load(admin, mappings)
    assert [tab.row_mapping(row) for row in range(4)] == [
        mappings[3], mappings[1], mappings[2], mappings[0]]
    assert not tab.has_changes()


def test_sort_after_save_preserves_ids_and_does_not_move_rows_mid_save(admin):
    second = dict(MAPPING, id=18, action="GET_GROUP_PROPERTIES")
    tab, network = load(admin, [second, MAPPING])
    tab.table_widget.item(0, 0).setText("ZComponent")
    tab.table_widget.item(1, 1).setText("CREATE")
    assert tab.row_mapping(0)["id"] == 17
    tab.save_changes()
    network.respond([dict(MAPPING, component="ZComponent")])
    assert network.last_payload()["roleFieldMappings"][0]["id"] == 18
    assert tab.row_mapping(0)["id"] == 17
    network.respond([dict(second, action="CREATE")])
    assert [tab.row_mapping(row)["id"] for row in range(2)] == [18, 17]
    assert not tab.has_changes()
    for row in range(2):
        for column in range(3):
            assert tab.table_widget.item(row, column).foreground().style() == QtCore.Qt.BrushStyle.NoBrush


@pytest.mark.parametrize("column", range(3))
def test_edits_use_attention_color_until_success_and_revert_restores_color(admin, column):
    tab, network = load(admin)
    item = tab.table_widget.item(0, column)
    original = item.text()
    item.setText(original + "Changed")
    assert item.foreground().color().name() == status_color("attention").name()
    item.setText(original)
    assert item.foreground().style() == QtCore.Qt.BrushStyle.NoBrush
    assert not tab.has_changes()
    item.setText(original + "Changed")
    tab.save_changes()
    assert network.messages[-1]["targetAction"] == tab.UPDATE
    updated = dict(MAPPING, **{tab.FIELDS[column]: item.text()})
    assert network.last_payload() == {"roleFieldMappings": [updated]}
    assert item.foreground().color().name() == status_color("attention").name()
    assert not tab.table_widget.isEnabled()
    network.respond([updated])
    assert item.foreground().style() == QtCore.Qt.BrushStyle.NoBrush
    assert not tab.has_changes()
    assert tab.table_widget.isEnabled()


def test_save_click_commits_active_cell_editor(admin, qtbot):
    window, _, _ = admin
    tab, network = load(admin)
    window.show()
    qtbot.waitExposed(window)
    window.activateWindow()
    QtWidgets.QApplication.processEvents()
    item = tab.table_widget.item(0, 2)
    tab.table_widget.editItem(item)
    editor = tab.table_widget.findChild(QtWidgets.QLineEdit)
    editor.setFocus()
    editor.selectAll()
    qtbot.keyClicks(editor, "editProps")
    qtbot.mouseClick(tab.save_button, QtCore.Qt.MouseButton.LeftButton)
    assert network.messages[-1]["targetAction"] == tab.UPDATE
    assert network.last_payload()["roleFieldMappings"][0]["fieldName"] == "editProps"


def test_create_assigns_hidden_id_and_later_update_uses_it(admin):
    tab, network = load(admin, [])
    tab.add_button.click()
    values = ['Component "quoted"', "ACTION", "editProps"]
    for column, value in enumerate(values):
        tab.table_widget.item(0, column).setText(value)
        assert tab.table_widget.item(0, column).foreground().color().name() == status_color("attention").name()
    tab.save_changes()
    created = dict(id=0, **dict(zip(tab.FIELDS, values)))
    assert network.messages[-1]["targetAction"] == tab.CREATE
    assert network.last_payload() == {"roleFieldMappings": [created]}
    created["id"] = 42
    network.respond([created])
    assert not tab.has_changes()
    assert tab.table_widget.columnCount() == 3
    tab.table_widget.item(0, 2).setText("viewProps")
    tab.save_changes()
    assert network.messages[-1]["targetAction"] == tab.UPDATE
    assert network.last_payload()["roleFieldMappings"][0]["id"] == 42


def test_delete_saved_row_is_staged_until_save(admin):
    tab, network = load(admin)
    message_count = len(network.messages)
    tab.table_widget.selectRow(0)
    tab.delete_button.click()
    assert tab.table_widget.rowCount() == 0
    assert len(network.messages) == message_count
    tab.save_changes()
    assert network.messages[-1]["targetAction"] == tab.DELETE
    assert network.last_payload()["roleFieldMappings"][0]["id"] == MAPPING["id"]
    network.respond("Operation successful")
    assert not tab.has_changes()


def test_delete_unsaved_row_needs_no_server_request(admin):
    tab, network = load(admin, [])
    message_count = len(network.messages)
    tab.add_row()
    tab.table_widget.selectRow(0)
    tab.delete_button.click()
    tab.save_changes()
    assert not tab.has_changes()
    assert tab.table_widget.rowCount() == 0
    assert len(network.messages) == message_count


@pytest.mark.parametrize("payload,encoded", [
    ("Permission denied", True), ("Permission denied", False), (["Invalid fieldName"], True)])
def test_failed_save_retains_attention_color_and_shows_error(admin, payload, encoded):
    tab, network = load(admin)
    item = tab.table_widget.item(0, 2)
    item.setText("invalid")
    tab.save_changes()
    network.respond(payload, code="BAD_REQUEST", encoded=encoded)
    assert item.text() == "invalid"
    assert item.foreground().color().name() == status_color("attention").name()
    assert "Request failed:" in tab.status_label.text()
    assert (payload if isinstance(payload, str) else payload[0]) in tab.status_label.text()
    assert tab.save_button.isEnabled()
    tab.save_changes()
    assert network.messages[-1]["targetAction"] == tab.UPDATE


def test_partial_save_failure_does_not_repeat_successful_changes(admin):
    second = dict(MAPPING, id=18, action="GET_GROUP_PROPERTIES")
    tab, network = load(admin, [MAPPING, second])
    tab.table_widget.item(0, 2).setText("editProps")
    tab.table_widget.item(1, 2).setText("editProps")
    tab.save_changes()
    network.respond([dict(MAPPING, fieldName="editProps")])
    assert network.last_payload()["roleFieldMappings"][0]["id"] == 18
    network.respond("Rejected", code="BAD_REQUEST")
    assert tab.table_widget.item(0, 2).foreground().style() == QtCore.Qt.BrushStyle.NoBrush
    assert tab.table_widget.item(1, 2).foreground().color().name() == status_color("attention").name()
    tab.save_changes()
    assert network.last_payload()["roleFieldMappings"][0]["id"] == 18


def test_delete_update_create_are_all_saved(admin):
    second = dict(MAPPING, id=18, action="GET_GROUP_PROPERTIES")
    tab, network = load(admin, [MAPPING, second])
    tab.table_widget.selectRow(0)
    tab.delete_rows()
    tab.table_widget.item(0, 2).setText("editProps")
    tab.add_row()
    for column, field in enumerate(tab.FIELDS):
        tab.table_widget.item(1, column).setText(MAPPING[field])
    tab.save_changes()
    assert network.messages[-1]["targetAction"] == tab.DELETE
    network.respond("Operation successful")
    assert network.messages[-1]["targetAction"] == tab.UPDATE
    network.respond([dict(second, fieldName="editProps")])
    assert network.messages[-1]["targetAction"] == tab.CREATE
    network.respond([dict(MAPPING, id=42)])
    assert not tab.has_changes()
    assert tab.status_label.text() == "Changes saved."


def test_tab_reselection_keeps_unsaved_edits_and_deletions(admin):
    window, _, _ = admin
    tab, network = load(admin, [MAPPING, dict(MAPPING, id=18)])
    tab.table_widget.item(0, 2).setText("editProps")
    tab.table_widget.selectRow(1)
    tab.delete_rows()
    window.tab_widget.setCurrentIndex(0)
    window.tab_widget.setCurrentIndex(1)
    network.respond([MAPPING, dict(MAPPING, id=18)])
    assert tab.table_widget.rowCount() == 1
    assert tab.table_widget.item(0, 2).text() == "editProps"
    assert tab.has_changes()
    assert "retained" in tab.status_label.text()


@pytest.mark.parametrize("column", range(3))
def test_blank_fields_prevent_all_save_requests(admin, column):
    tab, network = load(admin)
    tab.table_widget.item(0, column).setText("  ")
    count = len(network.messages)
    tab.save_changes()
    assert len(network.messages) == count
    assert "required" in tab.status_label.text()
    assert tab.has_changes()


@pytest.mark.parametrize("payload", [
    {}, "not JSON", [dict(MAPPING, id=0)], [dict(MAPPING, fieldName=None)]])
def test_invalid_get_response_is_visible_and_recoverable(admin, payload):
    window, tab, network = admin
    window.tab_widget.setCurrentIndex(1)
    network.respond(payload)
    assert "Request failed:" in tab.status_label.text()
    assert tab.table_widget.rowCount() == 0
    assert not tab.add_button.isEnabled()
    window.tab_widget.setCurrentIndex(0)
    window.tab_widget.setCurrentIndex(1)
    network.respond([MAPPING])
    assert tab.table_widget.rowCount() == 1
    assert tab.add_button.isEnabled()


def test_failed_delete_retains_pending_deletion(admin):
    tab, network = load(admin)
    tab.table_widget.selectRow(0)
    tab.delete_rows()
    tab.save_changes()
    network.respond("Permission denied", code="FORBIDDEN")
    assert tab.has_changes()
    tab.save_changes()
    assert network.messages[-1]["targetAction"] == tab.DELETE
    network.respond("Operation successful")
    assert not tab.has_changes()


def test_unrelated_response_cannot_clear_unsaved_changes(admin):
    tab, network = load(admin)
    tab.table_widget.item(0, 2).setText("editProps")
    tab.save_changes()
    network.respond([dict(MAPPING, fieldName="editProps")],
                    request=dict(requestId="different-request", targetAction=tab.UPDATE))
    assert tab.has_changes()
    assert not tab.table_widget.isEnabled()
    network.respond([dict(MAPPING, fieldName="editProps")])
    assert not tab.has_changes()


@pytest.mark.parametrize("payload", [[], [dict(MAPPING, id=999)]])
def test_invalid_save_response_retains_dirty_state(admin, payload):
    tab, network = load(admin)
    tab.table_widget.item(0, 2).setText("editProps")
    tab.save_changes()
    network.respond(payload)
    assert "Invalid save response" in tab.status_label.text()
    assert tab.table_widget.item(0, 2).foreground().color().name() == status_color("attention").name()
    assert tab.has_changes()


def test_connection_error_keeps_edits_and_reenables_controls(admin, monkeypatch):
    tab, network = load(admin)
    tab.table_widget.item(0, 2).setText("editProps")
    monkeypatch.setattr(network, "send_bytes", Mock(side_effect=OSError("Connection lost")))
    tab.save_changes()
    assert "Connection lost" in tab.status_label.text()
    assert tab.has_changes()
    assert tab.save_button.isEnabled()


def test_network_thread_response_is_delivered_to_ui(admin, qtbot):
    window, tab, network = admin
    window.tab_widget.setCurrentIndex(1)
    thread = Thread(target=network.respond, args=([MAPPING],))
    thread.start()
    thread.join(timeout=2)
    assert not thread.is_alive()
    qtbot.waitUntil(lambda: tab.table_widget.rowCount() == 1)
    assert tab.table_widget.item(0, 0).text() == "AdminComponent"
