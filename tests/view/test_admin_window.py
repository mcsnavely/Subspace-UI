import base64
import json
import os
from unittest.mock import Mock

import pytest

from PyQt5 import QtGui, QtWidgets
from PyQt5.QtWidgets import qApp
from pytestqt.qt_compat import qt_api

from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from tests.base_server_test_with_ui import BaseServerTestWithUi
from tests.view.view_data import SYSTEM_PROPS_RESPONSE, PLUGINS_RESPONSE, ROLES_RESPONSE_2, PLUGINS_RESPONSE_2
from view.custom_ui_components.admin.tabs.users_tab_widget import UsersTab


class TestAdminWindow(BaseServerTestWithUi):
    def test_user_role_lists_are_compact_dynamic_and_scrollable(self, qtbot):
        controller = Mock()
        controller.roles_model.contents = {}
        tabs = QtWidgets.QTabWidget()
        qtbot.addWidget(tabs)
        tab = UsersTab(tabs, controller)
        tabs.resize(580, 760)
        tabs.show()
        qtbot.waitExposed(tabs)
        assigned, available = tab.assigned_roles_list, tab.unassigned_roles_list
        initial_height = available.height()
        assert initial_height < 120
        available.addItems([f"{index}: Role {index}" for index in range(4)])
        qtbot.waitUntil(lambda: available.height() > initial_height)
        expanded_height = available.height()
        available.addItems([f"{index}: Role {index}" for index in range(4, 40)])
        qtbot.waitUntil(lambda: available.verticalScrollBar().maximum() > 0)
        assert available.height() == expanded_height
        assert assigned.height() == expanded_height
        assert expanded_height < 120
        available.setCurrentRow(39)
        tab.assign_role_button.click()
        assert assigned.item(0).text() == "39: Role 39"
        assert available.count() == 39
        assigned.setCurrentRow(0)
        tab.unassign_role_button.click()
        assert assigned.count() == 0
        assert available.count() == 40
        width = available.width()
        tabs.resize(780, 760)
        qtbot.waitUntil(lambda: available.width() > width)
        assert abs(assigned.width() - available.width()) <= 1
        available.clear()
        qtbot.waitUntil(lambda: available.height() == initial_height)

    def test_user_password_hash_wraps_without_changing_submitted_value(self, qtbot):
        controller = Mock()
        controller.roles_model.contents = {}
        tabs = QtWidgets.QTabWidget()
        qtbot.addWidget(tabs)
        tab = UsersTab(tabs, controller)
        password_hash = "abcdef0123456789" * 8
        tab.password_hash_label.setPlainText(password_hash)
        tab.first_name_text.setPlainText("Test")
        tab.last_name_text.setPlainText("User")
        tabs.resize(580, 820)
        tabs.show()
        qtbot.waitExposed(tabs)
        label = tab.password_hash_label
        qtbot.waitUntil(lambda: label.document().firstBlock().layout().lineCount() > 1)
        assert label.wordWrapMode() == QtGui.QTextOption.WrapAnywhere
        assert label.toPlainText() == password_hash
        assert label.isReadOnly()
        assert label.height() < 70
        assert label.horizontalScrollBar().maximum() == 0
        scroll = tab.findChild(QtWidgets.QScrollArea)
        assert scroll.horizontalScrollBar().maximum() == 0
        narrow_rows = label.document().firstBlock().layout().lineCount()
        tabs.resize(850, 820)
        qtbot.waitUntil(lambda: label.document().firstBlock().layout().lineCount() < narrow_rows)
        cursor = label.textCursor()
        cursor.select(QtGui.QTextCursor.Document)
        assert cursor.selectedText() == password_hash
        tab.update_user()
        assert controller.update_user.call_args.args[0].passwordHash == password_hash

    @staticmethod
    def check_plugin(id=None, name=None, version=None, key=None, description=None, row=0, table_widget=None):
        if id is not None:
            assert table_widget.item(row, 0).text() == id
        if name is not None:
            assert table_widget.item(row, 1).text() == name
        if version is not None:
            assert table_widget.item(row, 2).text() == version
        if key is not None:
            assert table_widget.item(row, 3).text() == key
        if description is not None:
            assert table_widget.item(row, 4).text() == description

    @staticmethod
    def verify_system_props_ui(props_widget, sys_name, sys_desc, sys_info, version, owner):
        assert props_widget.system_name_edit.toPlainText() == sys_name
        assert props_widget.system_description_edit.toPlainText() == sys_desc
        assert props_widget.system_info_edit.toPlainText() == sys_info
        assert props_widget.version_text.text() == version
        assert props_widget.owner_name_edit.toPlainText() == owner

    def test_admin_show(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.connect_and_login(qtbot, main_window, widget, context)

        widget.admin_on_click()
        qtbot.waitExposed(widget.admin_window)
        assert widget.admin_window is not None

    def test_system_props_populates_from_response(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="system", action="GET_GROUP_PROPERTIES",
                                               payload=SYSTEM_PROPS_RESPONSE, navigate_to_tab=0)

        assert widget.admin_window is not None
        TestAdminWindow.verify_system_props_ui(widget.admin_window.tab_widget.currentWidget(), "Electric Gypsy",
                                               "De-Centralize!", "mac pro", "0.1.0 alpha, April 2022", "jane owner")

    def test_system_props_modify(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="system", action="GET_GROUP_PROPERTIES",
                                               payload=SYSTEM_PROPS_RESPONSE, navigate_to_tab=0)

        widget.admin_window.tab_widget.currentWidget().system_name_edit.setPlainText("Blue Tile Lounge")
        widget.admin_window.tab_widget.currentWidget().system_description_edit.setPlainText("new description")
        widget.admin_window.tab_widget.currentWidget().system_info_edit.setPlainText("TRS-80")
        widget.admin_window.tab_widget.currentWidget().owner_name_edit.setPlainText("bare root")

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().system_info_submit_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qApp.processEvents()
        qtbot.wait(100)

        update_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                                  .having("targetAction", "SET_PROPERTIES_BY_ID")
                                                                  .build())

        assert len(update_messages) == 1
        update_message = json.loads(update_messages[0])
        update_payload = base64.b64decode(update_message["payload"])
        update_payload = update_payload.decode("utf-8")
        update_payload = json.loads(update_payload)

        assert len(update_payload["properties"]) == 4
        assert "Blue Tile Lounge" in update_payload["properties"][0]["value"]
        assert "new description" in update_payload["properties"][1]["value"]
        assert "TRS-80" in update_payload["properties"][2]["value"]
        assert "bare root" in update_payload["properties"][3]["value"]

    def test_large_image_save_waits_for_ack_and_retains_images_on_rejection(
            self, qtbot, server_good_logon, widget, main_window, context):
        self.setup_server_and_login(
            server_good_logon, qtbot, main_window, widget, context,
            request_id="system", action="GET_GROUP_PROPERTIES", payload=SYSTEM_PROPS_RESPONSE, navigate_to_tab=0)
        tab = widget.admin_window.tab_widget.currentWidget()
        pixels = os.urandom(512 * 512 * 4)
        image = QtGui.QImage(pixels, 512, 512, QtGui.QImage.Format_RGB32).copy()
        pixmap = QtGui.QPixmap.fromImage(image)
        tab.system_banner_view.ddi.set_image(pixmap)
        tab.owner_avatar_view.ddi.set_image(pixmap)
        encoded = tab.system_banner_view.image_to_base64()
        assert len(encoded) > 500_000
        controller = context.get_controller("admin_controller")
        refreshed = Mock(wraps=controller.get_system_properties)
        controller.get_system_properties = refreshed
        tab.system_info_submit_button.click()
        matcher = MessageMatcherBuilder(False).having("requestId", "upd_sys_prop_1").build()
        qtbot.waitUntil(lambda: len(server_good_logon.get_received_messages(matcher=matcher)) == 1)
        message = json.loads(server_good_logon.get_received_messages(matcher=matcher)[0])
        properties = json.loads(base64.b64decode(message["payload"]))["properties"]
        assert {prop["name"]: prop["value"] for prop in properties} == {
            "SystemBanner": encoded, "OwnerAvatar": encoded}
        assert not tab.system_info_submit_button.isEnabled()
        refreshed.assert_not_called()
        server_good_logon.send_to_client(self.create_response_message(
            request_id="upd_sys_prop_1", target_action="SET_PROPERTIES_BY_ID",
            response_code="BAD_REQUEST", error_message="Upload rejected"))
        qtbot.waitUntil(lambda: "Upload rejected" in tab.save_status.text())
        assert tab.system_info_submit_button.isEnabled()
        assert tab.system_banner_view.image_to_base64() == encoded
        assert tab.owner_avatar_view.image_to_base64() == encoded
        refreshed.assert_not_called()
        tab.system_info_submit_button.click()
        qtbot.waitUntil(lambda: len(server_good_logon.get_received_messages(matcher=matcher)) == 2)
        server_good_logon.send_to_client(self.create_response_message(
            request_id="upd_sys_prop_1", target_action="SET_PROPERTIES_BY_ID", response_code="OK"))
        qtbot.waitUntil(lambda: refreshed.call_count == 1)
        assert tab.save_status.text() == "System properties saved."

    @pytest.mark.parametrize("failure", ["socket", "encoding", "timeout"])
    def test_image_save_failure_is_retryable(
            self, qtbot, server_good_logon, widget, main_window, context, monkeypatch, failure):
        self.setup_server_and_login(
            server_good_logon, qtbot, main_window, widget, context,
            request_id="system", action="GET_GROUP_PROPERTIES", payload=SYSTEM_PROPS_RESPONSE, navigate_to_tab=0)
        tab = widget.admin_window.tab_widget.currentWidget()
        tab.system_name_edit.setPlainText("Unsaved name")
        controller = context.get_controller("admin_controller")
        send = Mock(side_effect=OSError("Bad file descriptor")) if failure == "socket" else Mock(return_value=True)
        monkeypatch.setattr(controller, "update_system_properties", send)
        if failure == "encoding":
            monkeypatch.setattr(tab.system_banner_view, "image_to_base64",
                                Mock(side_effect=ValueError("Unable to encode PNG")))
        tab.system_info_submit_button.click()
        if failure == "timeout":
            tab.save_timer.timeout.emit()
        assert "Save failed:" in tab.save_status.text()
        assert tab.system_info_submit_button.isEnabled()
        assert tab.is_accepting_user_input
        assert tab.system_name_edit.toPlainText() == "Unsaved name"

    def test_unchanged_system_properties_remain_editable(
            self, qtbot, server_good_logon, widget, main_window, context):
        self.setup_server_and_login(
            server_good_logon, qtbot, main_window, widget, context,
            request_id="system", action="GET_GROUP_PROPERTIES", payload=SYSTEM_PROPS_RESPONSE, navigate_to_tab=0)
        tab = widget.admin_window.tab_widget.currentWidget()
        tab.system_info_submit_button.click()
        assert tab.save_status.text() == "No changes to save."
        assert tab.system_info_submit_button.isEnabled()
        assert tab.is_accepting_user_input
        tab.system_name_edit.setPlainText("Next edit")
        tab.system_info_submit_button.click()
        assert tab.save_status.text() == "Saving..."

    def test_props_populate_from_response(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="properties", action="GET_GROUP_PROPERTIES",
                                               payload=SYSTEM_PROPS_RESPONSE, navigate_to_tab=2)

        assert widget.admin_window.tab_widget.currentWidget().table_widget.item(0, 2).text() == "Electric Gypsy"
        assert widget.admin_window.tab_widget.currentWidget().table_widget.item(1, 2).text() == "De-Centralize!"
        assert widget.admin_window.tab_widget.currentWidget().table_widget.item(2, 2).text() == "mac pro"
        assert widget.admin_window.tab_widget.currentWidget().table_widget.item(3, 2).text() == "0.1.0 alpha, April 2022"
        assert widget.admin_window.tab_widget.currentWidget().table_widget.item(5, 2).text() == "jane owner"

    def test_props_modify(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="properties", action="GET_GROUP_PROPERTIES",
                                               payload=SYSTEM_PROPS_RESPONSE, navigate_to_tab=2)

        TestAdminWindow.select_grid_cell(qtbot, widget.admin_window.tab_widget.currentWidget().table_widget, 5, 2)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().table_widget.viewport(), "x")
        TestAdminWindow.select_grid_cell(qtbot, widget.admin_window.tab_widget.currentWidget().table_widget, 4, 2)

        qApp.processEvents()
        qtbot.wait(100)
        update_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                                  .having("targetAction", "SET_PROPERTIES_BY_ID")
                                                                  .build())
        assert len(update_messages) > 0
        update_message = update_messages[0].decode("utf-8")
        update_message = json.loads(update_message)
        assert update_message["payload"] is not None
        payload = base64.b64decode(update_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["properties"][0]["value"] == "x"

    def test_props_delete(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="properties", action="GET_GROUP_PROPERTIES",
                                               payload=SYSTEM_PROPS_RESPONSE, navigate_to_tab=2)

        TestAdminWindow.select_grid_cell(qtbot, widget.admin_window.tab_widget.currentWidget().table_widget, 5, 2)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().delete_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        qtbot.wait(100)
        delete_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                                  .having("targetAction", "DELETE_NAMED_PROPERTIES")
                                                                  .build())
        assert len(delete_messages) > 0
        delete_message = delete_messages[0].decode("utf-8")
        delete_message = json.loads(delete_message)
        assert delete_message["payload"] is not None
        payload = base64.b64decode(delete_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["properties"][0]["name"] == "OwnerName"

    def test_props_add_ok(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="properties", action="GET_GROUP_PROPERTIES",
                                               payload=SYSTEM_PROPS_RESPONSE, navigate_to_tab=2)

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().add_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_property_dialog.name_input, "acme", delay=1)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_property_dialog.value_input,
                        "various explosives", delay=1)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().add_property_dialog.ok_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        qtbot.wait(100)
        add_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "CREATE_NAMED_PROPERTIES")
                                                               .build())
        assert len(add_messages) > 0
        add_message = add_messages[0].decode("utf-8")
        add_message = json.loads(add_message)
        assert add_message["payload"] is not None
        payload = base64.b64decode(add_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["properties"][0]["name"] == "acme"
        assert payload["properties"][0]["value"] == "various explosives"
        assert not widget.admin_window.tab_widget.currentWidget().add_property_dialog.isVisible()

    def test_props_add_cancel(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="properties", action="GET_GROUP_PROPERTIES",
                                               payload=SYSTEM_PROPS_RESPONSE, navigate_to_tab=2)

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().add_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_property_dialog.name_input, "acme", delay=1)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_property_dialog.value_input,
                        "various explosives", delay=1)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().add_property_dialog.cancel_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        qtbot.wait(100)
        add_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "CREATE_NAMED_PROPERTIES")
                                                               .build())
        assert len(add_messages) == 0
        assert not widget.admin_window.tab_widget.currentWidget().add_property_dialog.isVisible()

    def test_plugins_populate_from_response(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="plugins", action="GET_GROUP_PROPERTIES",
                                               payload=PLUGINS_RESPONSE, navigate_to_tab=3)

        TestAdminWindow.check_plugin(row=0, id="15",
                                     table_widget=widget.admin_window.tab_widget.currentWidget().plugins_table_widget,
                                     name="Super Chat", version="1.0", key="abc123", description="Chat with anyone")

    def test_plugins_modify_name(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="plugins", action="GET_GROUP_PROPERTIES",
                                               payload=PLUGINS_RESPONSE, navigate_to_tab=3)

        TestAdminWindow.select_grid_cell(qtbot, widget.admin_window.tab_widget.currentWidget().plugins_table_widget, 0, 1)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(), "a")
        TestAdminWindow.select_grid_cell(qtbot, widget.admin_window.tab_widget.currentWidget().plugins_table_widget, 0, 3)

        qApp.processEvents()
        qtbot.wait(100)
        update_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                                  .having("targetAction", "SET_PROPERTIES_BY_ID")
                                                                  .build())

        assert len(update_messages) > 0
        update_message = update_messages[0].decode("utf-8")
        update_message = json.loads(update_message)
        assert update_message["payload"] is not None
        payload = base64.b64decode(update_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["properties"][0]["name"] == "a"
        TestAdminWindow.check_plugin(row=0, id="15",
                                     table_widget=widget.admin_window.tab_widget.currentWidget().plugins_table_widget,
                                     version="1.0", key="abc123", description="Chat with anyone")

    def test_plugins_modify_key(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="plugins", action="GET_GROUP_PROPERTIES",
                                               payload=PLUGINS_RESPONSE, navigate_to_tab=3)

        TestAdminWindow.select_grid_cell(qtbot, widget.admin_window.tab_widget.currentWidget().plugins_table_widget, 0, 3)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(), "a")
        TestAdminWindow.select_grid_cell(qtbot, widget.admin_window.tab_widget.currentWidget().plugins_table_widget, 0, 4)

        qApp.processEvents()
        qtbot.wait(100)
        update_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                                  .having("targetAction", "SET_PROPERTIES_BY_ID")
                                                                  .build())

        assert len(update_messages) > 0
        update_message = update_messages[0].decode("utf-8")
        update_message = json.loads(update_message)
        assert update_message["payload"] is not None
        payload = base64.b64decode(update_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        payload_value = base64.b64decode(payload["properties"][0]["value"])
        payload_value = json.loads(payload_value)
        assert payload_value["key"] == "a"
        TestAdminWindow.check_plugin(row=0, id="15",
                                     table_widget=widget.admin_window.tab_widget.currentWidget().plugins_table_widget,
                                     name="Super Chat", version="1.0", description="Chat with anyone")

    def test_plugins_modify_version(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="plugins", action="GET_GROUP_PROPERTIES",
                                               payload=PLUGINS_RESPONSE, navigate_to_tab=3)

        TestAdminWindow.select_grid_cell(qtbot, widget.admin_window.tab_widget.currentWidget().plugins_table_widget, 0, 2)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(), "a")
        TestAdminWindow.select_grid_cell(qtbot, widget.admin_window.tab_widget.currentWidget().plugins_table_widget, 0, 4)

        qApp.processEvents()
        qtbot.wait(100)
        update_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                                  .having("targetAction", "SET_PROPERTIES_BY_ID")
                                                                  .build())

        assert len(update_messages) > 0
        update_message = update_messages[0].decode("utf-8")
        update_message = json.loads(update_message)
        assert update_message["payload"] is not None
        payload = base64.b64decode(update_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        payload_value = base64.b64decode(payload["properties"][0]["value"])
        payload_value = json.loads(payload_value)
        assert payload_value["version"] == "a"
        TestAdminWindow.check_plugin(row=0, id="15",
                                     table_widget=widget.admin_window.tab_widget.currentWidget().plugins_table_widget,
                                     name="Super Chat", key="abc123", description="Chat with anyone")

    def test_plugins_modify_description(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="plugins", action="GET_GROUP_PROPERTIES",
                                               payload=PLUGINS_RESPONSE, navigate_to_tab=3)

        TestAdminWindow.select_grid_cell(qtbot, widget.admin_window.tab_widget.currentWidget().plugins_table_widget, 0, 4)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(), "a")
        TestAdminWindow.select_grid_cell(qtbot, widget.admin_window.tab_widget.currentWidget().plugins_table_widget, 0, 1)

        qApp.processEvents()
        qtbot.wait(100)
        update_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                                  .having("targetAction", "SET_PROPERTIES_BY_ID")
                                                                  .build())
        assert len(update_messages) > 0
        update_message = update_messages[0].decode("utf-8")
        update_message = json.loads(update_message)
        assert update_message["payload"] is not None
        payload = base64.b64decode(update_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        payload_value = base64.b64decode(payload["properties"][0]["value"])
        payload_value = json.loads(payload_value)
        assert payload_value["description"] == "a"
        TestAdminWindow.check_plugin(row=0, id="15",
                                     table_widget=widget.admin_window.tab_widget.currentWidget().plugins_table_widget,
                                     name="Super Chat", version="1.0", key="abc123")

    def test_plugins_delete(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="plugins", action="GET_GROUP_PROPERTIES",
                                               payload=PLUGINS_RESPONSE, navigate_to_tab=3)

        assert widget.admin_window.tab_widget.currentWidget().plugin_delete_button.isEnabled() == False

        TestAdminWindow.select_grid_cell(qtbot, widget.admin_window.tab_widget.currentWidget().plugins_table_widget, 0, 4)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(), "a")

        assert widget.admin_window.tab_widget.currentWidget().plugin_delete_button.isEnabled() == True
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().plugin_delete_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        qtbot.wait(100)
        delete_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                                  .having("targetAction", "DELETE_NAMED_PROPERTIES")
                                                                  .build())

        assert len(delete_messages) > 0
        delete_message = delete_messages[0].decode("utf-8")
        delete_message = json.loads(delete_message)
        assert delete_message["payload"] is not None
        payload = base64.b64decode(delete_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert len(payload["properties"]) == 1
        assert payload["properties"][0]["name"] == "Super Chat"

    def test_plugins_add_ok(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="plugins", action="GET_GROUP_PROPERTIES",
                                               payload=PLUGINS_RESPONSE, navigate_to_tab=3)

        assert widget.admin_window.tab_widget.currentWidget().plugin_add_button.isEnabled() == True
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().plugin_add_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_plugin_dialog.name_input, "Food Fight", delay=1)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_plugin_dialog.version_input, "0.96 beta", delay=1)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_plugin_dialog.key_input, "def456", delay=1)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_plugin_dialog.description_input,
                        "Text-based food fight game", delay=1)

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().add_plugin_dialog.ok_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        qtbot.wait(100)
        add_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "CREATE_NAMED_PROPERTIES")
                                                               .build())

        assert len(add_messages) > 0
        add_message = add_messages[0].decode("utf-8")
        add_message = json.loads(add_message)
        assert add_message["payload"] is not None
        payload = base64.b64decode(add_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["properties"][0]["name"] == "Food Fight"

        payload_value = base64.b64decode(payload["properties"][0]["value"])
        payload_value = json.loads(payload_value)
        assert payload_value["version"] == "0.96 beta"
        assert payload_value["key"] == "def456"
        assert payload_value["description"] == "Text-based food fight game"
        assert not widget.admin_window.tab_widget.currentWidget().add_plugin_dialog.isVisible()

    def test_plugins_add_cancel(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="plugins", action="GET_GROUP_PROPERTIES",
                                               payload=PLUGINS_RESPONSE, navigate_to_tab=3)

        assert widget.admin_window.tab_widget.currentWidget().plugin_add_button.isEnabled()
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().plugin_add_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_plugin_dialog.name_input, "Food Fight", delay=1)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_plugin_dialog.version_input, "0.96 beta", delay=1)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_plugin_dialog.key_input, "def456", delay=1)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_plugin_dialog.description_input,
                        "Text-based food fight game", delay=1)

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().add_plugin_dialog.cancel_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        qtbot.wait(100)
        add_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "CREATE_NAMED_PROPERTIES")
                                                               .build())

        assert len(add_messages) == 0
        assert not widget.admin_window.tab_widget.currentWidget().add_plugin_dialog.isVisible()

    def test_users_populate_from_response(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=4)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().user_selection_box, "8: AdminGUI User")

        assert widget.admin_window.tab_widget.currentWidget().first_name_text.toPlainText() == "AdminGUI"
        assert widget.admin_window.tab_widget.currentWidget().last_name_text.toPlainText() == "User"

        assert widget.admin_window.tab_widget.currentWidget().exclude_from_lookup_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().black_listed_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().banned_checkbox.isChecked()

        assert len(widget.admin_window.tab_widget.currentWidget().assigned_roles_list) == 1
        assert widget.admin_window.tab_widget.currentWidget().assigned_roles_list.item(0).text() == "9: SuperAdminRole"

    def test_users_delete(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=4)

        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().user_selection_box, "23: Test User 3")
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().delete_user_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        qtbot.wait(100)
        delete_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "DELETE_PROPERTIES_BY_ID")
                                                               .build())
        assert len(delete_messages) == 1
        delete_message = delete_messages[0].decode("utf-8")
        delete_message = json.loads(delete_message)
        assert delete_message["payload"] is not None
        payload = base64.b64decode(delete_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["properties"][0]["id"] == 23

    def test_users_modify_all(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=4)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().user_selection_box, "23: Test User 3")

        widget.admin_window.tab_widget.currentWidget().first_name_text.clear()
        widget.admin_window.tab_widget.currentWidget().last_name_text.clear()

        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().first_name_text, "Ben")
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().last_name_text, "Dover")

        user_tab = widget.admin_window.tab_widget.currentWidget()
        initial_flags = {
            "excludeFromLookup": user_tab.exclude_from_lookup_checkbox.isChecked(),
            "blackListed": user_tab.black_listed_checkbox.isChecked(),
            "banned": user_tab.banned_checkbox.isChecked(),
        }
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().exclude_from_lookup_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().black_listed_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().banned_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        TestAdminWindow.select_list_box_item(qtbot, widget.admin_window.tab_widget.currentWidget().unassigned_roles_list, 0)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().assign_role_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().submit_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        qtbot.wait(100)
        modify_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "SET_PROPERTIES_BY_ID")
                                                               .build())

        assert len(modify_messages) == 1
        modify_message = modify_messages[0].decode("utf-8")
        modify_message = json.loads(modify_message)
        assert modify_message["payload"] is not None
        payload = base64.b64decode(modify_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["properties"][0]["name"] == "Ben.Dover"
        payload_value = base64.b64decode(payload["properties"][0]["value"])
        payload_value = json.loads(payload_value)
        assert payload_value["id"] == "23"
        assert payload_value["firstName"] == "Ben"
        assert payload_value["lastName"] == "Dover"
        assert payload_value["passwordHash"] == ""
        assert payload_value["ipAddress"] == ""
        assert payload_value["firstLogIn"] == ""
        assert payload_value["lastLogIn"] == ""
        for field, initial in initial_flags.items():
            assert payload_value[field] == (not initial)
        assert payload_value["assignedRoleIds"][0] == "9"

    def test_users_modify_remove_role(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=4)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().user_selection_box, "8: AdminGUI User")

        assert widget.admin_window.tab_widget.currentWidget().first_name_text.toPlainText() == "AdminGUI"
        assert widget.admin_window.tab_widget.currentWidget().last_name_text.toPlainText() == "User"

        assert widget.admin_window.tab_widget.currentWidget().exclude_from_lookup_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().black_listed_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().banned_checkbox.isChecked()

        assert len(widget.admin_window.tab_widget.currentWidget().assigned_roles_list) == 1
        assert widget.admin_window.tab_widget.currentWidget().assigned_roles_list.item(0).text() == "9: SuperAdminRole"

        TestAdminWindow.select_list_box_item(qtbot, widget.admin_window.tab_widget.currentWidget().assigned_roles_list, 0)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().unassign_role_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().submit_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        qtbot.wait(100)
        modify_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "SET_PROPERTIES_BY_ID")
                                                               .build())

        assert len(modify_messages) == 1
        modify_message = modify_messages[0].decode("utf-8")
        modify_message = json.loads(modify_message)
        assert modify_message["payload"] is not None
        payload = base64.b64decode(modify_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["properties"][0]["name"] == "AdminGUI.User"
        payload_value = base64.b64decode(payload["properties"][0]["value"])
        payload_value = json.loads(payload_value)
        assert payload_value["id"] == "8"
        assert payload_value["firstName"] == "AdminGUI"
        assert payload_value["lastName"] == "User"
        assert payload_value["passwordHash"] != ""
        assert len(payload_value["ipAddress"]) > 0
        assert len(payload_value["firstLogIn"]) > 0
        assert len(payload_value["lastLogIn"]) > 0
        assert payload_value["excludeFromLookup"]
        assert not payload_value["banned"]
        assert not payload_value["blackListed"]

        # the above values were the original values... the only change is the role ids
        assert len(payload_value["assignedRoleIds"]) == 0

    def test_users_add(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=4)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().user_selection_box, "8: AdminGUI User")

        qtbot.waitUntil(lambda: widget.admin_window.tab_widget.currentWidget().first_name_text.toPlainText() == "AdminGUI")
        assert widget.admin_window.tab_widget.currentWidget().last_name_text.toPlainText() == "User"

        assert widget.admin_window.tab_widget.currentWidget().exclude_from_lookup_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().black_listed_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().banned_checkbox.isChecked()

        assert len(widget.admin_window.tab_widget.currentWidget().assigned_roles_list) == 1
        assert widget.admin_window.tab_widget.currentWidget().assigned_roles_list.item(0).text() == "9: SuperAdminRole"

        widget.admin_window.tab_widget.currentWidget().first_name_text.clear()
        widget.admin_window.tab_widget.currentWidget().last_name_text.clear()

        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().first_name_text, "Johnny")
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().last_name_text, "Silverhand")

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().new_user_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        qtbot.wait(100)
        modify_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "CREATE_NAMED_PROPERTIES")
                                                               .build())

        assert len(modify_messages) == 1
        modify_message = modify_messages[0].decode("utf-8")
        modify_message = json.loads(modify_message)
        assert modify_message["payload"] is not None
        payload = base64.b64decode(modify_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["properties"][0]["name"] == "Johnny.Silverhand"
        payload_value = base64.b64decode(payload["properties"][0]["value"])
        payload_value = json.loads(payload_value)
        assert len(payload_value["id"]) == 0
        assert payload_value["firstName"] == "Johnny"
        assert payload_value["lastName"] == "Silverhand"
        assert payload_value["passwordHash"] == ""
        assert len(payload_value["ipAddress"]) == 0
        assert len(payload_value["firstLogIn"]) == 0
        assert len(payload_value["lastLogIn"]) == 0
        assert payload_value["excludeFromLookup"]
        assert not payload_value["banned"]
        assert not payload_value["blackListed"]
        assert len(payload_value["assignedRoleIds"]) == 1
        assert payload_value["assignedRoleIds"][0] == "9"

    def test_roles_populate_from_response(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=5)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().role_selection_box, "29: Registered User")

        qApp.processEvents()
        assert widget.admin_window.tab_widget.currentWidget().role_name_text.toPlainText() == "Registered User"
        assert widget.admin_window.tab_widget.currentWidget().role_enabled_checkbox.isChecked()
        assert len(widget.admin_window.tab_widget.currentWidget().date_created_value_label.text()) > 0

        assert not widget.admin_window.tab_widget.currentWidget().super_admin_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().view_properties_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().edit_properties_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().view_feeds_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().subscribe_feeds_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().view_messages_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().post_messages_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().user_lookup_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().access_all_plugins_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().connect_remotely_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().limit_connection_time_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().limit_daily_connections_checkbox.isChecked()

        assert widget.admin_window.tab_widget.currentWidget().minutes_per_connection_text.toPlainText() == "60"
        assert widget.admin_window.tab_widget.currentWidget().daily_connections_text.toPlainText() == "3"

        assert len(widget.admin_window.tab_widget.currentWidget().accessible_plugins_list) == 1
        assert widget.admin_window.tab_widget.currentWidget().accessible_plugins_list.item(0).text() == "15: Super Chat"

    def test_roles_delete(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=5)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().role_selection_box, "29: Registered User")

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().delete_role_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        qtbot.wait(100)
        delete_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "DELETE_NAMED_PROPERTIES")
                                                               .build())
        assert len(delete_messages) == 1
        delete_message = delete_messages[0].decode("utf-8")
        delete_message = json.loads(delete_message)
        assert delete_message["payload"] is not None
        payload = base64.b64decode(delete_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["properties"][0]["name"] == "Registered User"

    def test_roles_modify_all(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=5)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().role_selection_box, "9: Super Admin")

        assert widget.admin_window.tab_widget.currentWidget().role_name_text.toPlainText() == "SuperAdminRole"
        assert widget.admin_window.tab_widget.currentWidget().role_enabled_checkbox.isChecked()
        assert len(widget.admin_window.tab_widget.currentWidget().date_created_value_label.text()) == 0

        assert widget.admin_window.tab_widget.currentWidget().super_admin_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().view_properties_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().edit_properties_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().view_feeds_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().subscribe_feeds_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().view_messages_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().post_messages_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().user_lookup_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().access_all_plugins_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().connect_remotely_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().limit_connection_time_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().limit_daily_connections_checkbox.isChecked()

        assert widget.admin_window.tab_widget.currentWidget().minutes_per_connection_text.toPlainText() == ""
        assert widget.admin_window.tab_widget.currentWidget().daily_connections_text.toPlainText() == ""

        assert len(widget.admin_window.tab_widget.currentWidget().accessible_plugins_list) == 0

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().role_enabled_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().super_admin_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().view_properties_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().edit_properties_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().view_feeds_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().subscribe_feeds_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().view_messages_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().post_messages_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().user_lookup_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().access_all_plugins_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().connect_remotely_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().limit_connection_time_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().limit_daily_connections_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        widget.admin_window.tab_widget.currentWidget().minutes_per_connection_text.clear()
        widget.admin_window.tab_widget.currentWidget().daily_connections_text.clear()

        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().minutes_per_connection_text, "100")
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().daily_connections_text, "5")

        TestAdminWindow.select_list_box_item(qtbot, widget.admin_window.tab_widget.currentWidget().unaccessible_plugins_list, 0)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().access_plugin_add_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().submit_role_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        qtbot.wait(100)
        modify_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "SET_PROPERTIES_BY_ID")
                                                               .build())
        assert len(modify_messages) == 1
        modify_message = modify_messages[0].decode("utf-8")
        modify_message = json.loads(modify_message)
        assert modify_message["payload"] is not None
        payload = base64.b64decode(modify_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["properties"][0]["name"] == "SuperAdminRole"
        payload_value = base64.b64decode(payload["properties"][0]["value"])
        payload_value = json.loads(payload_value)

        assert payload_value["id"] == "9"
        assert payload_value["name"] == "SuperAdminRole"
        assert not payload_value["enabled"]
        assert payload_value["dateCreated"] == ""
        assert not payload_value["superAdmin"]
        assert payload_value["viewProps"]
        assert payload_value["editProps"]
        assert payload_value["viewFeeds"]
        assert payload_value["subscribeFeeds"]
        assert payload_value["viewMessages"]
        assert payload_value["postMessages"]
        assert payload_value["userLookup"]
        assert not payload_value["allPlugins"]
        assert not payload_value["connectRemotely"]
        assert payload_value["limitConnTime"]
        assert payload_value["minutesLimit"] == "100"
        assert payload_value["limitDailyConns"]
        assert payload_value["maxDailyConns"] == "5"
        assert len(payload_value["accessiblePlugins"]) == 1
        assert payload_value["accessiblePlugins"][0] == "15"

    def test_roles_modify_remove_plugin(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=5)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().role_selection_box, "29: Registered User")

        TestAdminWindow.select_list_box_item(qtbot, widget.admin_window.tab_widget.currentWidget().accessible_plugins_list, 0)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().access_plugin_remove_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().submit_role_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        qtbot.wait(100)
        modify_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "SET_PROPERTIES_BY_ID")
                                                               .build())
        assert len(modify_messages) == 1
        modify_message = modify_messages[0].decode("utf-8")
        modify_message = json.loads(modify_message)
        assert modify_message["payload"] is not None
        payload = base64.b64decode(modify_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["properties"][0]["name"] == "Registered User"
        payload_value = base64.b64decode(payload["properties"][0]["value"])
        payload_value = json.loads(payload_value)

        assert payload_value["id"] == "29"
        assert payload_value["name"] == "Registered User"
        assert payload_value["enabled"]
        assert len(payload_value["dateCreated"]) > 0
        assert not payload_value["superAdmin"]
        assert not payload_value["viewProps"]
        assert not payload_value["editProps"]
        assert payload_value["viewFeeds"]
        assert payload_value["subscribeFeeds"]
        assert payload_value["viewMessages"]
        assert payload_value["postMessages"]
        assert payload_value["userLookup"]
        assert not payload_value["allPlugins"]
        assert payload_value["connectRemotely"]
        assert payload_value["limitConnTime"]
        assert payload_value["minutesLimit"] == "60"
        assert payload_value["limitDailyConns"]
        assert payload_value["maxDailyConns"] == "3"
        assert len(payload_value["accessiblePlugins"]) == 0

    def test_roles_add(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=5)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().role_selection_box, "29: Registered User")

        assert widget.admin_window.tab_widget.currentWidget().role_name_text.toPlainText() == "Registered User"
        assert widget.admin_window.tab_widget.currentWidget().role_enabled_checkbox.isChecked()
        assert len(widget.admin_window.tab_widget.currentWidget().date_created_value_label.text()) > 0

        assert not widget.admin_window.tab_widget.currentWidget().super_admin_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().view_properties_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().edit_properties_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().view_feeds_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().subscribe_feeds_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().view_messages_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().post_messages_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().user_lookup_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().access_all_plugins_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().connect_remotely_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().limit_connection_time_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().limit_daily_connections_checkbox.isChecked()

        assert widget.admin_window.tab_widget.currentWidget().minutes_per_connection_text.toPlainText() == "60"
        assert widget.admin_window.tab_widget.currentWidget().daily_connections_text.toPlainText() == "3"

        assert len(widget.admin_window.tab_widget.currentWidget().accessible_plugins_list) == 1
        assert widget.admin_window.tab_widget.currentWidget().accessible_plugins_list.item(0).text() == "15: Super Chat"

        widget.admin_window.tab_widget.currentWidget().role_name_text.clear()
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().role_name_text, "Backup Registered User")

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().new_role_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        qtbot.wait(100)
        modify_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "CREATE_NAMED_PROPERTIES")
                                                               .build())

        assert len(modify_messages) == 1
        modify_message = modify_messages[0].decode("utf-8")
        modify_message = json.loads(modify_message)
        assert modify_message["payload"] is not None
        payload = base64.b64decode(modify_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["properties"][0]["name"] == "Backup Registered User"
        payload_value = base64.b64decode(payload["properties"][0]["value"])
        payload_value = json.loads(payload_value)
        assert len(payload_value["id"]) == 0

        assert payload_value["id"] == ""
        assert payload_value["name"] == "Backup Registered User"
        assert payload_value["enabled"]
        assert len(payload_value["dateCreated"]) > 0
        assert not payload_value["superAdmin"]
        assert not payload_value["viewProps"]
        assert not payload_value["editProps"]
        assert payload_value["viewFeeds"]
        assert payload_value["subscribeFeeds"]
        assert payload_value["viewMessages"]
        assert payload_value["postMessages"]
        assert payload_value["userLookup"]
        assert not payload_value["allPlugins"]
        assert payload_value["connectRemotely"]
        assert payload_value["limitConnTime"]
        assert payload_value["minutesLimit"] == "60"
        assert payload_value["limitDailyConns"]
        assert payload_value["maxDailyConns"] == "3"
        assert len(payload_value["accessiblePlugins"]) == 1
        assert payload_value["accessiblePlugins"][0] == "15"

    def test_roles_plugins_changed_add_new(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=5)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().role_selection_box, "29: Registered User")

        assert len(widget.admin_window.tab_widget.currentWidget().unaccessible_plugins_list) == 0

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="plugins", target_action="GET_GROUP_PROPERTIES", payload=PLUGINS_RESPONSE_2, response_code="OK"))

        qApp.processEvents()
        qtbot.wait(100)

        assert len(widget.admin_window.tab_widget.currentWidget().unaccessible_plugins_list) == 1
        assert widget.admin_window.tab_widget.currentWidget().unaccessible_plugins_list.item(0).text() == "16: Operation Overkill ]["

    def test_roles_plugins_changed_delete(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=5)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().role_selection_box, "9: Super Admin")

        TestAdminWindow.verify_listbox(widget.admin_window.tab_widget.currentWidget().unaccessible_plugins_list, ["15: Super Chat"])

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="plugins", target_action="GET_GROUP_PROPERTIES", payload="{\"properties\":[]}", response_code="OK"))

        qApp.processEvents()
        qtbot.wait(100)

        assert len(widget.admin_window.tab_widget.currentWidget().unaccessible_plugins_list) == 0

    def test_users_roles_changed_add_new(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=4)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().user_selection_box, "23: Test User 3")

        TestAdminWindow.verify_listbox(widget.admin_window.tab_widget.currentWidget().unassigned_roles_list,
                                       ["9: SuperAdminRole", "28: Guest", "29: Registered User"])

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="roles", target_action="GET_GROUP_PROPERTIES", payload=ROLES_RESPONSE_2, response_code="OK"))

        qApp.processEvents()
        qtbot.wait(100)

        TestAdminWindow.verify_listbox(widget.admin_window.tab_widget.currentWidget().unassigned_roles_list,
                                       ["9: SuperAdminRole", "28: Guest", "29: Registered User", "30: Banned User"])

    def test_users_roles_changed_delete(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=4)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().user_selection_box, "23: Test User 3")

        TestAdminWindow.verify_listbox(widget.admin_window.tab_widget.currentWidget().unassigned_roles_list,
                                       ["9: SuperAdminRole", "28: Guest", "29: Registered User"])

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="roles", target_action="GET_GROUP_PROPERTIES", payload="{\"properties\":[]}", response_code="OK"))

        qApp.processEvents()
        qtbot.wait(100)

        assert len(widget.admin_window.tab_widget.currentWidget().unassigned_roles_list) == 0
