# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import logging

from PyQt6 import QtWidgets
from PyQt6.QtCore import Qt, pyqtSlot

from PyQt6.QtWidgets import QListWidgetItem

from utils.utilities import extract_id_from_label, build_id_name_label
from view.custom_ui_components.admin.role_edit_dialog import RoleEditDialog, RolePermissionGroup
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout
from view.custom_ui_components.custom_ui_controls.compact_layout import compact_layout


logger = logging.getLogger(__name__)


class UserRolesTab(QtWidgets.QWidget):

    def __init__(self, tab_widget, admin_controller):
        super().__init__()
        self.__controller = admin_controller

        self.setObjectName("user_roles_tab")
        tab_widget.addTab(self, "User Roles")

        self.roles = None
        self.plug_ins = None
        self.selected_role_id = None
        self.accepted_role_property = None
        self.accepted_role_conflict = False
        self.accepted_role_settings_loaded = False
        self.roles_loaded = False
        self.prompt_shown = False

        self.accepted_role_box = QtWidgets.QComboBox(self)
        self.accepted_role_box.setObjectName("accepted_user_role_box")
        self.accepted_role_save = QtWidgets.QPushButton("Save Accepted User Role", self)
        self.accepted_role_save.clicked.connect(self.save_accepted_role)
        self.accepted_role_status = QtWidgets.QLabel(self)
        self.accepted_role_status.setWordWrap(True)

        role_selection_box = QtWidgets.QComboBox(self)
        self.role_selection_box = role_selection_box
        role_selection_box.setObjectName("role_selection_box")
        role_selection_box.currentIndexChanged.connect(self.role_selection_changed)

        horizontal_layout_widget_2 = QtWidgets.QWidget(self)
        horizontal_layout_widget_2.setObjectName("horizontalLayoutWidget_2")

        horizontal_layout_2 = ButtonFlowLayout(horizontal_layout_widget_2)
        horizontal_layout_2.setContentsMargins(0, 0, 0, 0)
        horizontal_layout_2.setObjectName("horizontalLayout_2")

        submit_role_button = QtWidgets.QPushButton(horizontal_layout_widget_2)
        self.submit_role_button = submit_role_button
        submit_role_button.setObjectName("submit_role_button")
        horizontal_layout_2.addWidget(submit_role_button)
        submit_role_button.setText("Edit Role")
        submit_role_button.clicked.connect(self.edit_role)

        new_role_button = QtWidgets.QPushButton(horizontal_layout_widget_2)
        self.new_role_button = new_role_button
        new_role_button.setObjectName("new_role_button")
        horizontal_layout_2.addWidget(new_role_button)
        new_role_button.setText("New Role")
        new_role_button.clicked.connect(self.add_role)

        delete_role_button = QtWidgets.QPushButton(horizontal_layout_widget_2)
        self.delete_role_button = delete_role_button
        delete_role_button.setObjectName("delete_role_button")
        horizontal_layout_2.addWidget(delete_role_button)
        delete_role_button.setText("Delete Role")
        delete_role_button.clicked.connect(self.delete_role)

        role_group_box = QtWidgets.QGroupBox(self)
        role_group_box.setObjectName("role_group_box")
        role_group_box.setTitle("Role")
        role_group_box.setStyleSheet("QGroupBox#role_group_box { border: none; }")

        role_name_label = QtWidgets.QLabel(role_group_box)
        role_name_label.setObjectName("role_name_label")
        role_name_label.setText("Name: ")

        role_enabled_label = QtWidgets.QLabel(role_group_box)
        role_enabled_label.setObjectName("role_enabled_label")
        role_enabled_label.setText("Enabled: ")

        role_access_modifiers_label = QtWidgets.QLabel(role_group_box)
        role_access_modifiers_label.setObjectName("role_access_modifiers_label")
        role_access_modifiers_label.setText("Access Modifiers: ")

        date_created_label = QtWidgets.QLabel(role_group_box)
        date_created_label.setObjectName("date_created_label")
        date_created_label.setText("Date Created:")

        role_enabled_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.role_enabled_checkbox = role_enabled_checkbox
        role_enabled_checkbox.setText("")
        role_enabled_checkbox.setObjectName("role_enabled_checkbox")

        role_name_text = QtWidgets.QPlainTextEdit(role_group_box)
        self.role_name_text = role_name_text
        role_name_text.setObjectName("role_name_text")

        date_created_value_label = QtWidgets.QLabel(role_group_box)
        self.date_created_value_label = date_created_value_label
        date_created_value_label.setObjectName("date_created_value_label")
        date_created_value_label.setText("Never")

        limit_daily_connections_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.limit_daily_connections_checkbox = limit_daily_connections_checkbox
        limit_daily_connections_checkbox.setObjectName("limit_daily_connections_checkbox")
        limit_daily_connections_checkbox.setText("Limit Daily Connections")

        limit_connection_time_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.limit_connection_time_checkbox = limit_connection_time_checkbox
        limit_connection_time_checkbox.setObjectName("limit_connection_time_checkbox")
        limit_connection_time_checkbox.setText("Limit Connection Time")

        max_daily_connections_label = QtWidgets.QLabel(role_group_box)
        max_daily_connections_label.setObjectName("max_daily_connections_label")
        max_daily_connections_label.setText("Max Daily Connections: ")

        time_per_connection_label = QtWidgets.QLabel(role_group_box)
        time_per_connection_label.setObjectName("time_per_connection_label")
        time_per_connection_label.setText("Time Limit Per Connection: ")

        minutes_per_connection_text = QtWidgets.QPlainTextEdit(role_group_box)
        self.minutes_per_connection_text = minutes_per_connection_text
        minutes_per_connection_text.setObjectName("minutes_per_connection_text")

        daily_connections_text = QtWidgets.QPlainTextEdit(role_group_box)
        self.daily_connections_text = daily_connections_text
        daily_connections_text.setObjectName("daily_connections_text")

        accessible_plugins_list = QtWidgets.QListWidget(role_group_box)
        self.accessible_plugins_list = accessible_plugins_list
        accessible_plugins_list.setObjectName("accessible_plugins_list")
        accessible_plugins_list.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.NoSelection)
        accessible_plugins_list.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        accessible_plugins_list.setDragDropMode(QtWidgets.QAbstractItemView.DragDropMode.NoDragDrop)

        minutes_label = QtWidgets.QLabel(role_group_box)
        minutes_label.setObjectName("minutes_label")
        minutes_label.setText("minutes")

        accessible_plugins_label = QtWidgets.QLabel(role_group_box)
        accessible_plugins_label.setObjectName("accessible_plugins_label")
        accessible_plugins_label.setText("Accessible Plug-Ins: ")

        self.permission_checkboxes = {}
        permissions = QtWidgets.QGridLayout()
        for group_index, (group_name, group_permissions) in enumerate(RoleEditDialog.PERMISSION_GROUPS):
            permission_group = RolePermissionGroup(group_name, role_group_box)
            permission_layout = permission_group.permission_layout
            for index, (_, attribute, text) in enumerate(group_permissions):
                checkbox = QtWidgets.QCheckBox(text, permission_group)
                checkbox.setObjectName(attribute)
                checkbox.setSizePolicy(QtWidgets.QSizePolicy.Policy.Fixed, QtWidgets.QSizePolicy.Policy.Fixed)
                setattr(self, attribute, checkbox)
                self.permission_checkboxes[attribute] = checkbox
                permission_layout.addWidget(checkbox, 1 + index // 2, index % 2)
            permissions.addWidget(
                permission_group, group_index // 2, group_index % 2, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)

        layout = QtWidgets.QVBoxLayout(self)
        accepted_role_form = QtWidgets.QFormLayout()
        accepted_role_form.addRow("Accepted user role:", self.accepted_role_box)
        layout.addLayout(accepted_role_form)
        layout.addWidget(self.accepted_role_save)
        layout.addWidget(self.accepted_role_status)
        layout.addWidget(role_selection_box)
        layout.addWidget(horizontal_layout_widget_2)
        layout.addWidget(role_group_box, 1)
        group_layout = QtWidgets.QVBoxLayout(role_group_box)
        form = QtWidgets.QFormLayout()
        form.setFieldGrowthPolicy(QtWidgets.QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.addRow(role_name_label, role_name_text)
        form.addRow(role_enabled_label, role_enabled_checkbox)
        role_enabled_checkbox.setSizePolicy(QtWidgets.QSizePolicy.Policy.Fixed, QtWidgets.QSizePolicy.Policy.Fixed)
        form.addRow(date_created_label, date_created_value_label)
        role_name_text.setMaximumHeight(36)
        group_layout.addLayout(form)
        group_layout.addWidget(role_access_modifiers_label)
        group_layout.addLayout(permissions)
        limits = QtWidgets.QFormLayout()
        for checkbox in (limit_connection_time_checkbox, limit_daily_connections_checkbox):
            checkbox.setSizePolicy(QtWidgets.QSizePolicy.Policy.Fixed, QtWidgets.QSizePolicy.Policy.Fixed)
        limits.addRow(limit_connection_time_checkbox)
        time_limit = QtWidgets.QHBoxLayout()
        time_limit.addWidget(minutes_per_connection_text)
        time_limit.addWidget(minutes_label)
        limits.addRow(time_per_connection_label, time_limit)
        limits.addRow(limit_daily_connections_checkbox)
        limits.addRow(max_daily_connections_label, daily_connections_text)
        for field in (minutes_per_connection_text, daily_connections_text):
            field.setMaximumHeight(36)
        group_layout.addLayout(limits)
        group_layout.addWidget(accessible_plugins_label)
        group_layout.addWidget(accessible_plugins_list, 1)
        compact_layout(self)
        permissions.setHorizontalSpacing(24)
        permissions.setVerticalSpacing(10)
        for group in role_group_box.findChildren(RolePermissionGroup):
            group.layout().setHorizontalSpacing(16)
            group.layout().setVerticalSpacing(6)
            group.update_minimum_size()

        role_name_text.setReadOnly(True)
        minutes_per_connection_text.setReadOnly(True)
        daily_connections_text.setReadOnly(True)
        for checkbox in (*self.permission_checkboxes.values(), role_enabled_checkbox,
                         limit_connection_time_checkbox, limit_daily_connections_checkbox):
            checkbox.setEnabled(False)

        self.__controller.roles_model.roles_model_changed.connect(self.roles_change)
        self.__controller.get_roles()

        self.__controller.properties_model.properties_model_changed.connect(self.accepted_role_settings_change)
        self.__controller.accepted_user_role_save_completed.connect(self.accepted_role_saved)
        self.__controller.get_properties()

        self.__controller.plugins_model.plugin_model_changed.connect(self.plugins_change)
        self.__controller.get_plugins()

    @pyqtSlot()
    def roles_change(self):
        self.roles = self.__controller.roles_model.contents or {}
        self.roles_loaded = True
        role_ids = list(self.roles)
        self.role_selection_box.blockSignals(True)
        self.role_selection_box.clear()
        self.role_selection_box.addItems(
            [build_id_name_label(role_id, self.roles[role_id].name) for role_id in role_ids])
        if self.selected_role_id in self.roles:
            selected_index = role_ids.index(self.selected_role_id)
        else:
            selected_index = 0 if role_ids else -1
        self.role_selection_box.setCurrentIndex(selected_index)
        self.role_selection_box.blockSignals(False)
        self.role_selection_changed()
        self.refresh_accepted_roles()

    @pyqtSlot()
    def accepted_role_settings_change(self):
        settings = [item for item in self.__controller.properties_model.contents
                    if item["name"] == "AcceptedUserRole"]
        self.accepted_role_conflict = len(settings) > 1
        self.accepted_role_property = settings[0] if len(settings) == 1 else None
        self.accepted_role_settings_loaded = True
        self.refresh_accepted_roles()

    def reload_accepted_role(self):
        self.accepted_role_settings_loaded = False
        self.roles_loaded = False
        self.__controller.get_properties()
        self.__controller.get_roles()

    def refresh_accepted_roles(self):
        role_id = self.accepted_role_property["value"] if self.accepted_role_property else None
        self.accepted_role_box.blockSignals(True)
        self.accepted_role_box.clear()
        self.accepted_role_box.addItem("Select a role", None)
        for role in (self.roles or {}).values():
            if role.enabled and not role.superAdmin:
                self.accepted_role_box.addItem(role.name, role.id)
        index = self.accepted_role_box.findData(role_id)
        self.accepted_role_box.setCurrentIndex(max(index, 0))
        self.accepted_role_box.blockSignals(False)
        if self.accepted_role_settings_loaded and self.roles_loaded:
            self.accepted_role_save.setEnabled(not self.accepted_role_conflict)
            self.accepted_role_status.setText(
                "Remove duplicate AcceptedUserRole properties in Admin > Properties."
                if self.accepted_role_conflict else
                ("" if index > 0 else "Select an enabled, non-superadmin role before approving access requests."))
            self.maybe_prompt_for_accepted_role()

    def maybe_prompt_for_accepted_role(self):
        if (self.prompt_shown or not self.accepted_role_settings_loaded or not self.roles_loaded
                or not self.window().isVisible() or self.accepted_role_box.currentIndex() > 0):
            return
        self.prompt_shown = True
        self.role_prompt = QtWidgets.QMessageBox(self.window())
        self.role_prompt.setWindowTitle("Accepted user role required")
        self.role_prompt.setText("Choose an enabled, non-superadmin role in Admin > User Roles before approving access requests.")
        self.role_prompt.setStandardButtons(QtWidgets.QMessageBox.StandardButton.Ok)
        self.role_prompt.setWindowModality(Qt.WindowModality.NonModal)
        self.role_prompt.show()

    def save_accepted_role(self):
        role_id = self.accepted_role_box.currentData()
        if role_id is None:
            self.accepted_role_status.setText("Select an enabled, non-superadmin role.")
            return
        self.accepted_role_save.setEnabled(False)
        self.accepted_role_status.setText("Saving accepted user role...")
        property_id = self.accepted_role_property["id"] if self.accepted_role_property else None
        try:
            logger.info("Saving accepted user role %s", role_id)
            self.__controller.save_accepted_user_role(property_id, role_id)
        except (OSError, RuntimeError, ValueError) as error:
            self.accepted_role_saved(False, str(error))

    @pyqtSlot(bool, str)
    def accepted_role_saved(self, success, error):
        if success:
            logger.info("Accepted user role saved")
        else:
            logger.warning("Accepted user role save failed: %s", error)
        self.accepted_role_save.setEnabled(True)
        self.accepted_role_status.setText("Accepted user role saved." if success else "Save failed: " + error)

    @pyqtSlot()
    def plugins_change(self):
        new_plugins = self.__controller.plugins_model.contents or {}
        # remove the deleted plugin(s) from all roles
        if self.plug_ins is not None and len(self.plug_ins) > 0 and len(self.plug_ins) > len(new_plugins):
            for key in set(self.plug_ins) - set(new_plugins):
                print("removing key " + key + " from all roles")
                if self.roles is not None:
                    for role_id, role in self.roles.items():
                        if key in role.accessiblePlugins:
                            role.accessiblePlugins.remove(key)
                            self.__controller.update_role(role)

        self.plug_ins = new_plugins
        self.role_selection_changed()

    def clear_roles_ui(self):
        self.submit_role_button.setEnabled(False)
        self.delete_role_button.setEnabled(False)
        self.role_name_text.clear()
        self.role_enabled_checkbox.setChecked(False)
        self.date_created_value_label.clear()

        for checkbox in self.permission_checkboxes.values():
            checkbox.setChecked(False)

        self.limit_connection_time_checkbox.setChecked(False)
        self.minutes_per_connection_text.clear()

        self.limit_daily_connections_checkbox.setChecked(False)
        self.daily_connections_text.clear()
        self.accessible_plugins_list.clear()

    def selected_role(self):
        selected_index = self.role_selection_box.currentIndex()
        if not self.roles or selected_index < 0:
            return None
        return self.roles.get(extract_id_from_label(self.role_selection_box.itemText(selected_index)))

    def role_selection_changed(self):
        selected_role = self.selected_role()
        if selected_role is None:
            self.clear_roles_ui()
            return

        self.selected_role_id = selected_role.id
        self.submit_role_button.setEnabled(True)
        self.delete_role_button.setEnabled(True)

        self.role_name_text.setPlainText(selected_role.name)
        self.role_enabled_checkbox.setChecked(bool(selected_role.enabled))
        self.date_created_value_label.setText(selected_role.dateCreated)

        for field, attribute, _ in RoleEditDialog.PERMISSIONS:
            self.permission_checkboxes[attribute].setChecked(bool(getattr(selected_role, field)))

        self.limit_connection_time_checkbox.setChecked(bool(selected_role.limitConnTime))
        self.minutes_per_connection_text.setPlainText(selected_role.minutesLimit)

        self.limit_daily_connections_checkbox.setChecked(bool(selected_role.limitDailyConns))
        self.daily_connections_text.setPlainText(selected_role.maxDailyConns)

        self.accessible_plugins_list.clear()
        for plugin_id in selected_role.accessiblePlugins:
            plugin = (self.plug_ins or {}).get(plugin_id)
            text = build_id_name_label(plugin.id, plugin.name) if plugin is not None else str(plugin_id)
            item = QListWidgetItem(text)
            item.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.accessible_plugins_list.addItem(item)

    def add_role(self):
        existing_names = {role.name for role in (self.roles or {}).values()}
        dialog = RoleEditDialog(self.plug_ins, existing_names=existing_names, parent=self)
        if dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted:
            self.__controller.add_role(dialog.to_role())

    def edit_role(self):
        selected_role = self.selected_role()
        if selected_role is None:
            return
        existing_names = {
            role.name for role_id, role in self.roles.items() if role_id != selected_role.id
        }
        dialog = RoleEditDialog(self.plug_ins, role=selected_role, existing_names=existing_names, parent=self)
        if dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted:
            self.__controller.update_role(dialog.to_role())

    def delete_role(self):
        selected_role = self.selected_role()
        if selected_role is not None:
            self.__controller.delete_role(selected_role.name)
