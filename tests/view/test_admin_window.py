import base64
import hashlib
import json
import os
from unittest.mock import Mock

import pytest

from PyQt5 import QtGui, QtWidgets
from PyQt5.QtWidgets import qApp
from pytestqt.qt_compat import qt_api

from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.data_transfer_objects.user_model import UserBuilder
from controller.data_transfer_objects.plugin_model import PluginBuilder
from controller.data_transfer_objects.user_role_model import RoleBuilder
from tests.base_server_test_with_ui import BaseServerTestWithUi
from tests.view.view_data import SYSTEM_PROPS_RESPONSE, PLUGINS_RESPONSE, ROLES_RESPONSE_2, PLUGINS_RESPONSE_2
from view.custom_ui_components.admin.tabs.users_tab_widget import UsersTab
from view.custom_ui_components.admin.user_edit_dialog import UserEditDialog
from view.custom_ui_components.admin.role_edit_dialog import RoleEditDialog, RolePermissionGroup
from view.custom_ui_components.admin.tabs.user_roles_tab_widget import UserRolesTab
from view.custom_ui_components.admin.tabs.system_properties_tab_widget import SystemPropertiesTab
from view.custom_ui_components.custom_ui_controls.drag_and_drop_viewer import DragAndDropViewer


class TestAdminWindow(BaseServerTestWithUi):
    @pytest.mark.parametrize("editing", [False, True])
    def test_user_dialog_role_buttons_are_top_aligned_between_lists(self, qtbot, editing):
        user = UserBuilder().with_id("1").build() if editing else None
        dialog = UserEditDialog({}, user=user)
        qtbot.addWidget(dialog)
        dialog.show()
        qtbot.waitExposed(dialog)

        for width, height in ((600, 500), (800, 650)):
            dialog.resize(width, height)
            qApp.processEvents()
            assigned = dialog.assigned_roles_list.geometry()
            available = dialog.unassigned_roles_list.geometry()
            assign = dialog.assign_role_button.geometry()
            unassign = dialog.unassign_role_button.geometry()
            assert assigned.top() == available.top() == assign.top()
            assert assigned.right() < assign.left() < available.left()
            assert assigned.right() < unassign.left() < available.left()
            button_layout = dialog.layout().itemAt(1).layout().itemAtPosition(1, 1).layout()
            assert button_layout.spacing() == 0
            gap = button_layout.itemAt(1).geometry().top() - \
                button_layout.itemAt(0).geometry().bottom() - 1
            assert 0 <= gap < button_layout.itemAt(0).geometry().height() // 2
            assert assign.left() == unassign.left()

    def test_users_tab_is_read_only_and_restores_selection_after_refresh(self, qtbot):
        controller = Mock()
        controller.roles_model.contents = {}
        controller.users_model.contents = [
            UserBuilder().with_id("1").with_first_name("First").with_last_name("User")
            .with_password("stored-password-hash").build(),
            UserBuilder().with_id("2").with_first_name("Second").with_last_name("User").build(),
        ]
        tabs = QtWidgets.QTabWidget()
        qtbot.addWidget(tabs)
        tab = UsersTab(tabs, controller)
        tab.users_change()

        assert tab.user_selection_box.currentIndex() == 0
        assert tab.selected_user_id == "1"
        assert tab.password_hash_label.toPlainText() == "stored-password-hash"
        assert tab.first_name_text.isReadOnly()
        assert tab.last_name_text.isReadOnly()
        assert not tab.exclude_from_lookup_checkbox.isEnabled()
        assert not tab.banned_checkbox.isEnabled()
        assert not tab.black_listed_checkbox.isEnabled()
        assert tab.findChild(QtWidgets.QListWidget, "unassigned_roles_list") is None
        assert tab.findChild(QtWidgets.QPushButton, "assign_role_button") is None
        assert tab.findChild(QtWidgets.QPushButton, "unassign_role_button") is None

        tab.user_selection_box.setCurrentIndex(1)
        assert tab.selected_user_id == "2"
        controller.users_model.contents = [
            UserBuilder().with_id("2").with_first_name("Second").with_last_name("Updated").build(),
            UserBuilder().with_id("1").with_first_name("First").with_last_name("User").build(),
        ]
        tab.users_change()
        assert tab.user_selection_box.currentIndex() == 0
        assert tab.selected_user_id == "2"
        assert tab.last_name_text.toPlainText() == "Updated"

        controller.users_model.contents = [
            UserBuilder().with_id("1").with_first_name("First").with_last_name("User").build(),
        ]
        tab.users_change()
        assert tab.selected_user_id == "1"
        assert tab.user_selection_box.currentIndex() == 0

        controller.users_model.contents = []
        tab.users_change()
        assert tab.user_id_value_label.text() == ""
        assert not tab.submit_button.isEnabled()
        assert not tab.delete_user_button.isEnabled()

    def test_user_info_values_use_one_line_and_align_with_labels(self, qtbot):
        controller = Mock()
        controller.roles_model.contents = {}
        user = UserBuilder().with_id("12").with_first_name("First").with_last_name("User").build()
        user.ipAddress = "2001:0db8:85a3:0000:0000:8a2e:0370:7334"
        user.firstLogIn = user.lastLogIn = "1761920000"
        controller.users_model.contents = [user]
        tabs = QtWidgets.QTabWidget()
        qtbot.addWidget(tabs)
        tab = UsersTab(tabs, controller)
        tabs.addTab(tab, "Users")
        tab.users_change()
        tabs.resize(700, 700)
        tabs.show()
        qtbot.waitExposed(tabs)
        form = tab.user_id_value_label.parentWidget().layout().itemAt(0).layout()
        for value in (tab.user_id_value_label, tab.ip_address_value_label,
                      tab.first_log_in_value_label, tab.last_log_in_value_label):
            label = form.labelForField(value)
            assert value.text()
            assert not value.wordWrap()
            assert value.size() == value.sizeHint()
            assert value.height() == value.fontMetrics().height() or value.height() == label.height()
            assert value.geometry().top() == label.geometry().top()
            assert value.geometry().center().y() == label.geometry().center().y()
        tab.user_id_value_label.setText("123456789")
        qApp.processEvents()
        assert tab.user_id_value_label.size() == tab.user_id_value_label.sizeHint()

    def test_user_info_displays_iso_connection_time(self, qtbot):
        controller = Mock()
        controller.roles_model.contents = {}
        user = UserBuilder().with_id("12").with_first_name("First").with_last_name("User").build()
        user.lastLogIn = "2026-10-17T13:00:00Z"
        controller.users_model.contents = [user]
        tabs = QtWidgets.QTabWidget()
        qtbot.addWidget(tabs)
        tab = UsersTab(tabs, controller)
        tab.users_change()
        assert tab.last_log_in_value_label.text() not in ("", "Unknown")
        user.lastLogIn = "invalid"
        tab.users_change()
        assert tab.last_log_in_value_label.text() == "Unknown"

    def test_assigned_roles_list_uses_spare_space_and_remains_immutable_and_scrollable(self, qtbot):
        controller = Mock()
        controller.roles_model.contents = {}
        tabs = QtWidgets.QTabWidget()
        qtbot.addWidget(tabs)
        tab = UsersTab(tabs, controller)
        tabs.resize(580, 760)
        tabs.show()
        qtbot.waitExposed(tabs)
        qtbot.wait(20)
        assigned = tab.assigned_roles_list
        initial_height = assigned.height()
        assert initial_height > 120
        assigned.addItems([f"{index}: Role {index}" for index in range(40)])
        qtbot.waitUntil(lambda: assigned.verticalScrollBar().maximum() > 0)
        assert assigned.height() == initial_height
        assert assigned.selectionMode() == QtWidgets.QAbstractItemView.NoSelection
        assert assigned.editTriggers() == QtWidgets.QAbstractItemView.NoEditTriggers
        assert assigned.dragDropMode() == QtWidgets.QAbstractItemView.NoDragDrop
        assigned.setFocus()
        qtbot.keyClicks(assigned, "Changed")
        qtbot.keyClick(assigned, qt_api.QtCore.Qt.Key_Delete)
        assert assigned.count() == 40
        assert assigned.item(0).text() == "0: Role 0"
        width = assigned.width()
        tabs.resize(780, 1300)
        qtbot.waitUntil(lambda: assigned.width() > width and assigned.height() > initial_height)
        assigned.clear()
        assigned.addItems([f"{index}: Role {index}" for index in range(12)])
        qtbot.waitUntil(lambda: assigned.verticalScrollBar().maximum() == 0)
        tabs.resize(580, 520)
        qtbot.waitUntil(lambda: assigned.verticalScrollBar().maximum() > 0)
        assert assigned.height() >= assigned.minimumHeight()
        assigned.clear()
        tabs.resize(580, 760)
        qtbot.waitUntil(lambda: assigned.height() == initial_height)

    def test_system_multiline_fields_stay_at_one_third_normal_height(self, qtbot):
        tabs = QtWidgets.QTabWidget()
        qtbot.addWidget(tabs)
        welcome = QtWidgets.QWidget()
        qtbot.addWidget(welcome)
        tab = SystemPropertiesTab(tabs, Mock(), welcome)
        tabs.resize(700, 650)
        tabs.show()
        qtbot.waitExposed(tabs)
        fields = (tab.system_description_edit, tab.system_info_edit)
        for field in fields:
            field.setPlainText("\n".join(f"Line {index}" for index in range(12)))
        small_heights = [field.height() for field in fields]
        normal_editor = QtWidgets.QPlainTextEdit()
        qtbot.addWidget(normal_editor)
        assert small_heights == [normal_editor.sizeHint().height() // 3] * 2
        assert all(field.verticalScrollBar().maximum() > 0 for field in fields)
        tabs.resize(1000, 1600)
        qApp.processEvents()
        assert [field.height() for field in fields] == small_heights
        assert all(field.verticalScrollBar().maximum() > 0 for field in fields)
        assert tab.system_name_edit.height() == tab.owner_name_edit.height() == 36
        scroll = tab.findChild(QtWidgets.QScrollArea)
        assert scroll.verticalScrollBarPolicy() == qt_api.QtCore.Qt.ScrollBarAlwaysOff
        tabs.resize(700, 400)
        qtbot.waitUntil(lambda: all(field.height() < height for field, height in zip(fields, small_heights)))
        assert scroll.verticalScrollBarPolicy() == qt_api.QtCore.Qt.ScrollBarAlwaysOff
        assert all(field.toPlainText().endswith("Line 11") for field in fields)

    def test_roles_plugin_list_uses_spare_space_without_stretching_form_controls(self, qtbot):
        tabs = QtWidgets.QTabWidget()
        qtbot.addWidget(tabs)
        tab = UserRolesTab(tabs, Mock())
        tabs.resize(700, 850)
        tabs.show()
        qtbot.waitExposed(tabs)
        plugins = tab.accessible_plugins_list
        initial_height = plugins.height()
        plugins.addItems([f"{index}: Plug-in {index}" for index in range(18)])
        qtbot.waitUntil(lambda: plugins.verticalScrollBar().maximum() > 0)
        tabs.resize(1000, 1400)
        qtbot.waitUntil(lambda: plugins.height() > initial_height)
        qtbot.waitUntil(lambda: plugins.verticalScrollBar().maximum() == 0)
        assert tab.role_name_text.height() == 36
        assert tab.minutes_per_connection_text.height() == 36
        assert tab.findChild(QtWidgets.QScrollArea) is None
        plugins.clear()
        qApp.processEvents()
        assert plugins.height() > initial_height
        tabs.resize(700, 450)
        qtbot.waitUntil(lambda: plugins.height() < initial_height)
        assert plugins.height() >= plugins.minimumHeight()

    def test_user_password_hash_wraps_without_changing_submitted_value(self, qtbot):
        controller = Mock()
        controller.roles_model.contents = {}
        tabs = QtWidgets.QTabWidget()
        qtbot.addWidget(tabs)
        tab = UsersTab(tabs, controller)
        password_hash = "abcdef0123456789" * 8
        user = UserBuilder().with_id("7").with_first_name("Test").with_last_name("User") \
            .with_password(password_hash).build()
        dialog = UserEditDialog({}, user=user)
        assert dialog.password_input.echoMode() == QtWidgets.QLineEdit.Password
        dialog.first_name_input.setText("Updated")
        updated_user = dialog.to_user()
        assert updated_user.firstName == "Updated"
        assert updated_user.passwordHash == password_hash
        assert user.firstName == "Test"
        dialog.password_input.setText("plain text password")
        updated_user = dialog.to_user()
        assert updated_user.passwordHash == UserBuilder.hash_password("plain text password")
        assert updated_user.passwordHash != "plain text password"
        tab.password_hash_label.setPlainText(password_hash)
        tabs.resize(580, 820)
        tabs.show()
        qtbot.waitExposed(tabs)
        assert tab.first_name_text.isReadOnly()
        assert tab.last_name_text.isReadOnly()
        assert not tab.exclude_from_lookup_checkbox.isEnabled()
        label = tab.password_hash_label
        qtbot.waitUntil(lambda: label.document().firstBlock().layout().lineCount() > 1)
        assert label.wordWrapMode() == QtGui.QTextOption.WrapAnywhere
        assert label.toPlainText() == password_hash
        assert label.isReadOnly()
        assert label.height() < 70
        assert label.horizontalScrollBar().maximum() == 0
        assert tab.findChild(QtWidgets.QScrollArea) is None
        narrow_rows = label.document().firstBlock().layout().lineCount()
        tabs.resize(850, 820)
        qtbot.waitUntil(lambda: label.document().firstBlock().layout().lineCount() < narrow_rows)
        cursor = label.textCursor()
        cursor.select(QtGui.QTextCursor.Document)
        assert cursor.selectedText() == password_hash

    @staticmethod
    def build_role(role_id, name, plugins=None):
        return RoleBuilder().with_id(role_id).with_name(name).enabled(True) \
            .with_date_created("01/01/2024, 00:00:00").accessible_plugins(plugins or []).build()

    def test_roles_tab_is_read_only_and_restores_selection_after_refresh(self, qtbot):
        controller = Mock()
        controller.plugins_model.contents = {"15": PluginBuilder().with_id("15").with_name("Super Chat").build()}
        controller.roles_model.contents = {
            "1": self.build_role("1", "First Role"),
            "2": self.build_role("2", "Second Role", ["15", "99"]),
        }
        tabs = QtWidgets.QTabWidget()
        qtbot.addWidget(tabs)
        tab = UserRolesTab(tabs, controller)
        tab.plugins_change()
        tab.roles_change()

        assert tab.role_selection_box.currentIndex() == 0
        assert tab.selected_role_id == "1"
        assert tab.role_name_text.toPlainText() == "First Role"
        assert tab.role_name_text.isReadOnly()
        assert tab.minutes_per_connection_text.isReadOnly()
        assert tab.daily_connections_text.isReadOnly()
        for checkbox in tab.findChildren(QtWidgets.QCheckBox):
            assert not checkbox.isEnabled()
        assert tab.findChild(QtWidgets.QListWidget, "unaccessible_plugins_list") is None
        assert tab.submit_role_button.text() == "Edit Role"

        tab.role_selection_box.setCurrentIndex(1)
        assert tab.selected_role_id == "2"
        TestAdminWindow.verify_listbox(tab.accessible_plugins_list, ["15: Super Chat", "99"])
        plugins = tab.accessible_plugins_list
        assert plugins.selectionMode() == QtWidgets.QAbstractItemView.NoSelection
        assert plugins.editTriggers() == QtWidgets.QAbstractItemView.NoEditTriggers
        assert plugins.dragDropMode() == QtWidgets.QAbstractItemView.NoDragDrop
        assert not plugins.item(0).flags() & qt_api.QtCore.Qt.ItemIsEditable
        assert not plugins.item(0).flags() & qt_api.QtCore.Qt.ItemIsSelectable

        controller.roles_model.contents = {
            "3": self.build_role("3", "Third Role"),
            "2": self.build_role("2", "Second Updated", ["15"]),
            "1": self.build_role("1", "First Role"),
        }
        tab.roles_change()
        assert tab.role_selection_box.currentIndex() == 1
        assert tab.selected_role_id == "2"
        assert tab.role_name_text.toPlainText() == "Second Updated"

        controller.roles_model.contents = {
            "3": self.build_role("3", "Third Role"),
            "1": self.build_role("1", "First Role"),
        }
        tab.roles_change()
        assert tab.role_selection_box.currentIndex() == 0
        assert tab.selected_role_id == "3"

        controller.roles_model.contents = {}
        tab.roles_change()
        assert tab.role_name_text.toPlainText() == ""
        assert not tab.submit_role_button.isEnabled()
        assert not tab.delete_role_button.isEnabled()

    def test_accepted_user_role_is_unset_and_excludes_disabled_and_superadmin_roles(self, qtbot):
        controller = Mock()
        controller.roles_model.contents = {
            "1": RoleBuilder().with_id("1").with_name("Admin").enabled(True).super_admin(True).build(),
            "2": RoleBuilder().with_id("2").with_name("Normal").enabled(True).super_admin(False).build(),
            "3": RoleBuilder().with_id("3").with_name("Disabled").enabled(False).super_admin(False).build(),
        }
        controller.properties_model.contents = []
        tabs = QtWidgets.QTabWidget()
        qtbot.addWidget(tabs)
        tab = UserRolesTab(tabs, controller)
        tab.roles_change()
        tab.accepted_role_settings_change()
        assert tab.accepted_role_box.currentData() is None
        assert tab.accepted_role_box.count() == 2
        tab.save_accepted_role()
        controller.save_accepted_user_role.assert_not_called()
        tab.accepted_role_box.setCurrentIndex(1)
        tab.save_accepted_role()
        controller.save_accepted_user_role.assert_called_once_with(None, "2")
        tab.accepted_role_saved(True, "")
        controller.properties_model.contents = [{"id": 40, "name": "AcceptedUserRole", "value": "2"}]
        tab.accepted_role_settings_change()
        assert tab.accepted_role_box.currentData() == "2"
        controller.save_accepted_user_role.side_effect = OSError("network unavailable")
        tab.save_accepted_role()
        assert tab.accepted_role_save.isEnabled()
        assert "network unavailable" in tab.accepted_role_status.text()
        controller.roles_model.contents["2"].enabled = False
        tab.roles_change()
        assert tab.accepted_role_box.currentData() is None
        assert "before approving" in tab.accepted_role_status.text()
        controller.properties_model.contents.append(
            {"id": 41, "name": "AcceptedUserRole", "value": "2"})
        tab.accepted_role_settings_change()
        assert not tab.accepted_role_save.isEnabled()
        assert "duplicate" in tab.accepted_role_status.text()

    def test_read_only_user_and_role_checkboxes_stay_visible_next_to_labels(self, qtbot, qapp):
        from utils.button_visibility import install_button_visibility
        visibility = install_button_visibility(qapp)
        try:
            self._verify_read_only_checkboxes_visible(qtbot)
        finally:
            qapp.removeEventFilter(visibility)
            del qapp._enabled_button_visibility

    def _verify_read_only_checkboxes_visible(self, qtbot):
        controller = Mock()
        controller.plugins_model.contents = {}
        controller.roles_model.contents = {"1": self.build_role("1", "First Role")}
        controller.users_model.contents = [
            UserBuilder().with_id("1").with_first_name("First").with_last_name("User").build()]
        tabs = QtWidgets.QTabWidget()
        qtbot.addWidget(tabs)
        users = UsersTab(tabs, controller)
        roles = UserRolesTab(tabs, controller)
        tabs.addTab(users, "Users")
        tabs.addTab(roles, "User Roles")
        users.users_change()
        roles.roles_change()
        tabs.show()
        for tab in (users, roles):
            tabs.setCurrentWidget(tab)
            qtbot.wait(10)
            checkboxes = tab.findChildren(QtWidgets.QCheckBox)
            assert checkboxes
            for checkbox in checkboxes:
                assert not checkbox.isEnabled()
                assert checkbox.isVisible(), checkbox.objectName()
        tabs.setCurrentWidget(users)
        users.banned_checkbox.setChecked(True)
        assert users.banned_checkbox.isVisible()

    @pytest.mark.parametrize("editing", [False, True])
    def test_role_permission_sections_are_borderless_and_controls_do_not_overlap(self, qtbot, editing):
        if editing:
            page = RoleEditDialog({})
            qtbot.addWidget(page)
        else:
            tabs = QtWidgets.QTabWidget()
            qtbot.addWidget(tabs)
            page = UserRolesTab(tabs, Mock())
            tabs.resize(800, 1000)
            tabs.show()
        page.show()
        qtbot.waitExposed(page)
        groups = page.findChildren(RolePermissionGroup)
        assert {group.heading.text() for group in groups} == {
            "Administration", "Properties", "Feeds", "Messages", "Users", "Chat Rooms", "Files"}
        for group in groups:
            assert group.heading.font().bold()
            checkboxes = group.findChildren(QtWidgets.QCheckBox)
            for index, checkbox in enumerate(checkboxes):
                assert checkbox.isVisible()
                assert group.rect().contains(checkbox.geometry())
                assert checkbox.width() >= checkbox.sizeHint().width()
                assert checkbox.height() >= checkbox.sizeHint().height()
                assert not group.heading.geometry().intersects(checkbox.geometry())
                for other in checkboxes[index + 1:]:
                    assert not checkbox.geometry().intersects(other.geometry())

    def test_role_dialog_builds_role_and_validates_name(self, qtbot):
        plugins = {
            "15": PluginBuilder().with_id("15").with_name("Super Chat").build(),
            "16": PluginBuilder().with_id("16").with_name("Operation Overkill").build(),
        }
        role = self.build_role("2", "Existing", ["15", "99"])
        dialog = RoleEditDialog(plugins, role=role, existing_names={"Other"})
        qtbot.addWidget(dialog)
        TestAdminWindow.verify_listbox(dialog.accessible_plugins_list, ["15: Super Chat"])
        TestAdminWindow.verify_listbox(dialog.unaccessible_plugins_list, ["16: Operation Overkill"])
        dialog.name_input.setText("Other")
        dialog.validate_and_accept()
        assert dialog.result() != QtWidgets.QDialog.Accepted
        assert "already exists" in dialog.error_label.text()
        dialog.name_input.setText("Renamed")
        dialog.super_admin_checkbox.setChecked(True)
        dialog.view_users_checkbox.setChecked(True)
        dialog.chat_rooms_checkbox.setChecked(True)
        dialog.six_degrees_checkbox.setChecked(True)
        dialog.minutes_per_connection_input.setText("30")
        updated = dialog.to_role()
        assert updated.id == "2"
        assert updated.name == "Renamed"
        assert updated.superAdmin
        assert updated.viewUsers and updated.chatRooms and updated.sixDegrees
        assert updated.minutesLimit == "30"
        assert updated.accessiblePlugins == ["99", "15"]
        assert updated.dateCreated == role.dateCreated
        assert role.name == "Existing"

        new_dialog = RoleEditDialog(plugins)
        qtbot.addWidget(new_dialog)
        new_dialog.validate_and_accept()
        assert new_dialog.error_label.text() == "Name is required."
        assert new_dialog.accessible_plugins_list.count() == 0
        assert new_dialog.unaccessible_plugins_list.count() == 2
        assert {group.heading.text() for group in dialog.findChildren(RolePermissionGroup)} >= {
            "Administration", "Properties", "Feeds", "Messages", "Users", "Chat Rooms", "Files"}

    @pytest.mark.parametrize("editing", [False, True])
    def test_role_dialog_plugin_buttons_are_top_aligned_between_lists(self, qtbot, editing):
        role = self.build_role("1", "Role") if editing else None
        dialog = RoleEditDialog({}, role=role)
        qtbot.addWidget(dialog)
        dialog.show()
        qtbot.waitExposed(dialog)
        dialog.resize(700, 650)
        qApp.processEvents()
        accessible = dialog.accessible_plugins_list.geometry()
        available = dialog.unaccessible_plugins_list.geometry()
        add = dialog.access_plugin_add_button.geometry()
        remove = dialog.access_plugin_remove_button.geometry()
        assert accessible.top() == available.top() == add.top()
        assert add.top() < remove.top() <= add.bottom() + 1
        assert accessible.right() < add.left() < available.left()
        assert add.left() == remove.left()

    @staticmethod
    def configure_role_dialog(monkeypatch, configure):
        def exec_dialog(dialog):
            assert isinstance(dialog, RoleEditDialog)
            configure(dialog)
            return QtWidgets.QDialog.Accepted

        monkeypatch.setattr(RoleEditDialog, "exec_", exec_dialog)

    @staticmethod
    def configure_user_dialog(monkeypatch, configure):
        def exec_dialog(dialog):
            assert isinstance(dialog, UserEditDialog)
            configure(dialog)
            return QtWidgets.QDialog.Accepted

        monkeypatch.setattr(UserEditDialog, "exec_", exec_dialog)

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
    def verify_system_props_ui(props_widget, sys_name, sys_desc, sys_info, owner):
        assert props_widget.system_name_edit.toPlainText() == sys_name
        assert props_widget.system_description_edit.toPlainText() == sys_desc
        assert props_widget.system_info_edit.toPlainText() == sys_info
        assert not hasattr(props_widget, "version_text")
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
                                               "De-Centralize!", "mac pro", "jane owner")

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

    @pytest.mark.parametrize("removed_names", [
        ("SystemBanner",), ("OwnerAvatar",), ("SystemBanner", "OwnerAvatar"),
    ])
    def test_system_image_removal_saves_null_values_and_is_retryable(
            self, qtbot, server_good_logon, widget, main_window, context, monkeypatch, removed_names):
        pixmap = QtGui.QPixmap(32, 32)
        pixmap.fill(QtGui.QColor("blue"))
        encoder = DragAndDropViewer(None)
        qtbot.addWidget(encoder)
        encoder.ddi.set_image(pixmap)
        encoded = encoder.image_to_base64()
        response = json.loads(SYSTEM_PROPS_RESPONSE)
        for prop in response["properties"]:
            if prop["name"] in ("SystemBanner", "OwnerAvatar"):
                prop["value"] = encoded
        self.setup_server_and_login(
            server_good_logon, qtbot, main_window, widget, context,
            request_id="system", action="GET_GROUP_PROPERTIES", payload=json.dumps(response), navigate_to_tab=0)
        tab = widget.admin_window.tab_widget.currentWidget()
        images = {
            "SystemBanner": (tab.system_banner_view, tab.remove_system_banner_checkbox),
            "OwnerAvatar": (tab.owner_avatar_view, tab.remove_owner_avatar_checkbox),
        }
        matcher = MessageMatcherBuilder(False).having("requestId", "upd_sys_prop_1").build()
        for name in removed_names:
            viewer, checkbox = images[name]
            assert isinstance(checkbox, QtWidgets.QCheckBox)
            label = tab.findChild(QtWidgets.QLabel,
                                  "system_banner_label" if name == "SystemBanner" else "owner_avatar_label")
            assert checkbox.parentWidget() is label.parentWidget()
            label_layout = label.parentWidget().layout()
            assert label_layout.itemAt(0).widget() is label
            assert label_layout.itemAt(1).widget() is checkbox
            assert checkbox.geometry().top() > label.geometry().bottom()
            checkbox.click()
            assert checkbox.isChecked()
            assert not viewer.isEnabled()
            checkbox.click()
            assert not checkbox.isChecked()
            assert viewer.isEnabled()
        tab.system_info_submit_button.click()
        qtbot.waitUntil(lambda: tab.save_worker is None)
        assert tab.save_status.text() == "No changes to save."
        for name in removed_names:
            images[name][1].click()
        for viewer, _ in images.values():
            assert viewer.image_to_base64() == encoded
        assert server_good_logon.get_received_messages(matcher=matcher) == []
        controller = context.get_controller("admin_controller")
        refreshed = Mock()
        monkeypatch.setattr(controller, "get_system_properties", refreshed)
        tab.system_info_submit_button.click()
        qtbot.waitUntil(lambda: len(server_good_logon.get_received_messages(matcher=matcher)) == 1)
        message = json.loads(server_good_logon.get_received_messages(matcher=matcher)[0])
        properties = json.loads(base64.b64decode(message["payload"]))["properties"]
        assert {prop["name"]: (prop["id"], prop["value"]) for prop in properties} == {
            name: (5 if name == "SystemBanner" else 15, None) for name in removed_names}
        server_good_logon.send_to_client(self.create_response_message(
            request_id="upd_sys_prop_1", target_action="SET_PROPERTIES_BY_ID",
            response_code="BAD_REQUEST", error_message="Removal rejected"))
        qtbot.waitUntil(lambda: "Removal rejected" in tab.save_status.text())
        for name in removed_names:
            assert images[name][1].isChecked()
            assert images[name][0].image_to_base64() == encoded
        tab.system_info_submit_button.click()
        qtbot.waitUntil(lambda: len(server_good_logon.get_received_messages(matcher=matcher)) == 2)
        server_good_logon.send_to_client(self.create_response_message(
            request_id="upd_sys_prop_1", target_action="SET_PROPERTIES_BY_ID", response_code="OK"))
        qtbot.waitUntil(lambda: refreshed.call_count == 1)
        for prop in response["properties"]:
            if prop["name"] in removed_names:
                prop["value"] = None
        controller.received_system_properties_response(self.create_response_message(
            request_id="system", target_action="GET_GROUP_PROPERTIES", payload=json.dumps(response)))
        assert tab.save_status.text() == "System properties saved."
        for name, (viewer, checkbox) in images.items():
            assert viewer.image_to_base64() == ("" if name in removed_names else encoded)
            assert not checkbox.isChecked()
            assert viewer.isEnabled()
        assert tab.system_properties.get_system_banner()[0] == 5
        assert tab.system_properties.get_owner_avatar()[0] == 15
        tab.system_info_submit_button.click()
        qtbot.waitUntil(lambda: tab.save_worker is None)
        assert tab.save_status.text() == "No changes to save."
        for name in removed_names:
            images[name][0].ddi.set_image(pixmap)
        tab.system_info_submit_button.click()
        qtbot.waitUntil(lambda: len(server_good_logon.get_received_messages(matcher=matcher)) == 3)
        message = json.loads(server_good_logon.get_received_messages(matcher=matcher)[2])
        properties = json.loads(base64.b64decode(message["payload"]))["properties"]
        assert {prop["name"]: (prop["id"], prop["value"]) for prop in properties} == {
            name: (5 if name == "SystemBanner" else 15, encoded) for name in removed_names}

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

    def test_image_submit_keeps_ui_responsive_during_encoding_and_stalled_send(
            self, qtbot, server_good_logon, widget, main_window, context, monkeypatch):
        import threading
        from time import perf_counter
        from view.custom_ui_components.custom_ui_controls.drag_and_drop_viewer import encode_image

        self.setup_server_and_login(
            server_good_logon, qtbot, main_window, widget, context,
            request_id="system", action="GET_GROUP_PROPERTIES", payload=SYSTEM_PROPS_RESPONSE, navigate_to_tab=0)
        tab = widget.admin_window.tab_widget.currentWidget()
        pixels = os.urandom(2048 * 2048 * 4)
        image = QtGui.QImage(pixels, 2048, 2048, QtGui.QImage.Format_RGB32).copy()
        pixmap = QtGui.QPixmap.fromImage(image)
        tab.system_banner_view.ddi.set_image(pixmap)
        tab.owner_avatar_view.ddi.set_image(pixmap)
        encoding_started = threading.Event()
        sending_started = threading.Event()
        release_encoding = threading.Event()
        release_send = threading.Event()
        gui_thread = threading.get_ident()
        encoded_images = []

        def encode(snapshot):
            assert threading.get_ident() != gui_thread
            encoding_started.set()
            if not release_encoding.wait(5):
                raise TimeoutError("Encoding gate was not released")
            value = encode_image(snapshot)
            encoded_images.append(value)
            return value

        submitted = []

        def send(previous, updated):
            assert threading.get_ident() != gui_thread
            sending_started.set()
            if not release_send.wait(5):
                raise TimeoutError("Send gate was not released")
            submitted.append(updated)
            # Exercise an acknowledgement arriving before the worker's sent signal.
            context.get_controller("admin_controller").system_properties_save_completed.emit(True, "")
            return True

        monkeypatch.setattr(
            "view.custom_ui_components.admin.tabs.system_properties_tab_widget.encode_image", encode)
        monkeypatch.setattr(context.get_controller("admin_controller"), "update_system_properties", send)
        start = perf_counter()
        try:
            tab.system_info_submit_button.click()
            assert perf_counter() - start < 0.5
            qtbot.waitUntil(encoding_started.is_set)
            assert not tab.system_info_submit_button.isEnabled()
            heartbeat = []
            qt_api.QtCore.QTimer.singleShot(0, lambda: heartbeat.append(True))
            qtbot.waitUntil(lambda: bool(heartbeat), timeout=500)
            release_encoding.set()
            qtbot.waitUntil(sending_started.is_set, timeout=5000)
            heartbeat.clear()
            qt_api.QtCore.QTimer.singleShot(0, lambda: heartbeat.append(True))
            qtbot.waitUntil(lambda: bool(heartbeat), timeout=500)
            tab.system_name_edit.setPlainText("UI remains responsive")
            assert not tab.system_info_submit_button.isEnabled()
        finally:
            release_encoding.set()
            release_send.set()
            qtbot.waitUntil(lambda: tab.save_worker is None, timeout=5000)
        assert len(encoded_images) == 2
        assert all(len(value) > 10_000_000 for value in encoded_images)
        assert submitted[0].get_system_banner()[1] == encoded_images[0]
        assert submitted[0].get_owner_avatar()[1] == encoded_images[1]
        assert QtGui.QImage.fromData(base64.b64decode(encoded_images[0])) == image
        assert tab.save_status.text() == "System properties saved."
        assert tab.system_info_submit_button.isEnabled()
        assert not tab.save_timer.isActive()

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
            monkeypatch.setattr("view.custom_ui_components.admin.tabs.system_properties_tab_widget.encode_image",
                                Mock(side_effect=ValueError("Unable to encode PNG")))
        tab.system_info_submit_button.click()
        qtbot.waitUntil(lambda: tab.save_worker is None)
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
        qtbot.waitUntil(lambda: tab.save_worker is None)
        assert tab.save_status.text() == "No changes to save."
        assert tab.system_info_submit_button.isEnabled()
        assert tab.is_accepting_user_input
        tab.system_name_edit.setPlainText("Next edit")
        tab.system_info_submit_button.click()
        qtbot.waitUntil(lambda: tab.save_status.text() == "Saving...")
        assert tab.save_status.text() == "Saving..."

    def test_props_populate_from_response(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="properties", action="GET_GROUP_PROPERTIES",
                                               payload=SYSTEM_PROPS_RESPONSE, navigate_to_tab=2)

        assert widget.admin_window.tab_widget.currentWidget().table_widget.item(0, 2).text() == "Electric Gypsy"
        assert widget.admin_window.tab_widget.currentWidget().table_widget.item(1, 2).text() == "De-Centralize!"
        assert widget.admin_window.tab_widget.currentWidget().table_widget.item(2, 2).text() == "mac pro"
        assert widget.admin_window.tab_widget.currentWidget().table_widget.item(4, 2).text() == "jane owner"
        table = widget.admin_window.tab_widget.currentWidget().table_widget
        assert "SubspaceVersion" not in [table.item(row, 1).text() for row in range(table.rowCount())]

    def test_props_modify(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="properties", action="GET_GROUP_PROPERTIES",
                                               payload=SYSTEM_PROPS_RESPONSE, navigate_to_tab=2)

        TestAdminWindow.select_grid_cell(qtbot, widget.admin_window.tab_widget.currentWidget().table_widget, 4, 2)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().table_widget.viewport(), "x")
        TestAdminWindow.select_grid_cell(qtbot, widget.admin_window.tab_widget.currentWidget().table_widget, 3, 2)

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

        TestAdminWindow.select_grid_cell(qtbot, widget.admin_window.tab_widget.currentWidget().table_widget, 4, 2)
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

    def test_users_modify_all(self, qtbot, server_good_logon, widget, main_window, context, monkeypatch):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=4)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().user_selection_box, "23: Test User 3")

        user_tab = widget.admin_window.tab_widget.currentWidget()
        initial_flags = {
            "excludeFromLookup": user_tab.exclude_from_lookup_checkbox.isChecked(),
            "blackListed": user_tab.black_listed_checkbox.isChecked(),
            "banned": user_tab.banned_checkbox.isChecked(),
        }
        def configure(dialog):
            dialog.first_name_input.setText("Ben")
            dialog.last_name_input.setText("Dover")
            dialog.password_input.setText("edited plain text")
            dialog.exclude_from_lookup_checkbox.setChecked(not initial_flags["excludeFromLookup"])
            dialog.black_listed_checkbox.setChecked(not initial_flags["blackListed"])
            dialog.banned_checkbox.setChecked(not initial_flags["banned"])
            dialog.unassigned_roles_list.setCurrentRow(0)
            dialog.assign_role_button.click()

        TestAdminWindow.configure_user_dialog(monkeypatch, configure)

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
        assert payload_value["passwordHash"] == UserBuilder.hash_password("edited plain text")
        assert base64.b64decode(payload_value["passwordHash"]).decode("ascii") == \
            hashlib.sha256(b"edited plain text").hexdigest()
        assert payload_value["passwordHash"] != "edited plain text"
        assert payload_value["ipAddress"] == ""
        assert payload_value["firstLogIn"] == ""
        assert payload_value["lastLogIn"] == ""
        for field, initial in initial_flags.items():
            assert payload_value[field] == (not initial)
        assert payload_value["assignedRoleIds"][0] == "9"

    def test_users_modify_remove_role(self, qtbot, server_good_logon, widget, main_window, context, monkeypatch):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=4)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().user_selection_box, "8: AdminGUI User")

        assert widget.admin_window.tab_widget.currentWidget().first_name_text.toPlainText() == "AdminGUI"
        assert widget.admin_window.tab_widget.currentWidget().last_name_text.toPlainText() == "User"

        assert widget.admin_window.tab_widget.currentWidget().exclude_from_lookup_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().black_listed_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().banned_checkbox.isChecked()

        assert len(widget.admin_window.tab_widget.currentWidget().assigned_roles_list) == 1
        assert widget.admin_window.tab_widget.currentWidget().assigned_roles_list.item(0).text() == "9: SuperAdminRole"

        def configure(dialog):
            dialog.assigned_roles_list.setCurrentRow(0)
            dialog.unassign_role_button.click()

        TestAdminWindow.configure_user_dialog(monkeypatch, configure)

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

    def test_users_add(self, qtbot, server_good_logon, widget, main_window, context, monkeypatch):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=4)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().user_selection_box, "8: AdminGUI User")

        qtbot.waitUntil(lambda: widget.admin_window.tab_widget.currentWidget().first_name_text.toPlainText() == "AdminGUI")
        assert widget.admin_window.tab_widget.currentWidget().last_name_text.toPlainText() == "User"

        assert widget.admin_window.tab_widget.currentWidget().exclude_from_lookup_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().black_listed_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().banned_checkbox.isChecked()

        assert len(widget.admin_window.tab_widget.currentWidget().assigned_roles_list) == 1
        assert widget.admin_window.tab_widget.currentWidget().assigned_roles_list.item(0).text() == "9: SuperAdminRole"

        def configure(dialog):
            dialog.first_name_input.setText("Johnny")
            dialog.last_name_input.setText("Silverhand")
            dialog.password_input.setText("new plain text")
            dialog.exclude_from_lookup_checkbox.setChecked(True)
            dialog.unassigned_roles_list.setCurrentRow(0)
            dialog.assign_role_button.click()

        TestAdminWindow.configure_user_dialog(monkeypatch, configure)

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
        assert payload_value["passwordHash"] == UserBuilder.hash_password("new plain text")
        assert base64.b64decode(payload_value["passwordHash"]).decode("ascii") == \
            hashlib.sha256(b"new plain text").hexdigest()
        assert payload_value["passwordHash"] != "new plain text"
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

    def test_roles_modify_all(self, qtbot, server_good_logon, widget, main_window, context, monkeypatch):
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

        def configure(dialog):
            for checkbox in (dialog.enabled_checkbox, dialog.super_admin_checkbox,
                             dialog.view_properties_checkbox, dialog.edit_properties_checkbox,
                             dialog.view_feeds_checkbox, dialog.subscribe_feeds_checkbox,
                             dialog.view_messages_checkbox, dialog.post_messages_checkbox,
                             dialog.user_lookup_checkbox, dialog.access_all_plugins_checkbox,
                             dialog.connect_remotely_checkbox, dialog.limit_connection_time_checkbox,
                             dialog.limit_daily_connections_checkbox):
                checkbox.setChecked(not checkbox.isChecked())
            dialog.minutes_per_connection_input.setText("100")
            dialog.daily_connections_input.setText("5")
            dialog.unaccessible_plugins_list.setCurrentRow(0)
            dialog.access_plugin_add_button.click()

        TestAdminWindow.configure_role_dialog(monkeypatch, configure)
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

    def test_roles_modify_remove_plugin(self, qtbot, server_good_logon, widget, main_window, context, monkeypatch):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=5)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().role_selection_box, "29: Registered User")

        def configure(dialog):
            dialog.accessible_plugins_list.setCurrentRow(0)
            dialog.access_plugin_remove_button.click()

        TestAdminWindow.configure_role_dialog(monkeypatch, configure)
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

    def test_roles_add(self, qtbot, server_good_logon, widget, main_window, context, monkeypatch):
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

        def configure(dialog):
            assert dialog.name_input.text() == ""
            dialog.name_input.setText("Backup Registered User")
            for checkbox in (dialog.enabled_checkbox, dialog.view_feeds_checkbox,
                             dialog.subscribe_feeds_checkbox, dialog.view_messages_checkbox,
                             dialog.post_messages_checkbox, dialog.user_lookup_checkbox,
                             dialog.connect_remotely_checkbox, dialog.limit_connection_time_checkbox,
                             dialog.limit_daily_connections_checkbox):
                checkbox.setChecked(True)
            dialog.minutes_per_connection_input.setText("60")
            dialog.daily_connections_input.setText("3")
            dialog.unaccessible_plugins_list.setCurrentRow(0)
            dialog.access_plugin_add_button.click()

        TestAdminWindow.configure_role_dialog(monkeypatch, configure)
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

    def test_roles_plugins_changed_add_new(self, qtbot, server_good_logon, widget, main_window, context, monkeypatch):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=5)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().role_selection_box, "29: Registered User")

        available = []
        TestAdminWindow.configure_role_dialog(
            monkeypatch, lambda dialog: available.append(
                [dialog.unaccessible_plugins_list.item(i).text() for i in range(dialog.unaccessible_plugins_list.count())]))
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().submit_role_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        assert available[-1] == []

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="plugins", target_action="GET_GROUP_PROPERTIES", payload=PLUGINS_RESPONSE_2, response_code="OK"))

        qApp.processEvents()
        qtbot.wait(100)

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().submit_role_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        assert available[-1] == ["16: Operation Overkill ]["]

    def test_roles_plugins_changed_delete(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=5)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().role_selection_box, "29: Registered User")

        TestAdminWindow.verify_listbox(widget.admin_window.tab_widget.currentWidget().accessible_plugins_list, ["15: Super Chat"])

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="plugins", target_action="GET_GROUP_PROPERTIES", payload="{\"properties\":[]}", response_code="OK"))

        qApp.processEvents()
        qtbot.wait(100)

        assert len(widget.admin_window.tab_widget.currentWidget().accessible_plugins_list) == 0

    def test_users_roles_changed_add_new(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=4)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().user_selection_box, "23: Test User 3")

        TestAdminWindow.verify_listbox(widget.admin_window.tab_widget.currentWidget().assigned_roles_list, [])

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="roles", target_action="GET_GROUP_PROPERTIES", payload=ROLES_RESPONSE_2, response_code="OK"))

        qApp.processEvents()
        qtbot.wait(100)

        tab = widget.admin_window.tab_widget.currentWidget()
        TestAdminWindow.verify_listbox(tab.assigned_roles_list, [])
        dialog = UserEditDialog(tab.roles)
        qtbot.addWidget(dialog)
        TestAdminWindow.verify_listbox(dialog.unassigned_roles_list,
                                      ["9: SuperAdminRole", "28: Guest", "29: Registered User", "30: Banned User"])

    def test_users_roles_changed_delete(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=4)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().user_selection_box, "23: Test User 3")

        TestAdminWindow.verify_listbox(widget.admin_window.tab_widget.currentWidget().assigned_roles_list, [])

        server_good_logon.send_to_client(BaseServerTestWithUi.create_response_message(
            request_id="roles", target_action="GET_GROUP_PROPERTIES", payload="{\"properties\":[]}", response_code="OK"))

        qApp.processEvents()
        qtbot.wait(100)

        assert len(widget.admin_window.tab_widget.currentWidget().assigned_roles_list) == 0
