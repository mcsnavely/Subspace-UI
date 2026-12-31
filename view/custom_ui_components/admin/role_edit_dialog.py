# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from copy import deepcopy

from PyQt6 import QtWidgets
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QListWidgetItem

from controller.data_transfer_objects.user_role_model import RoleBuilder
from utils.utilities import build_id_name_label, extract_id_from_label, get_now_timestamp
from view.custom_ui_components.custom_ui_controls.list_item_mover_button import ListItemMoverButton


ROLE_PERMISSION_GROUPS = (
    ("Administration", (
        ("superAdmin", "super_admin_checkbox", "Is Super Admin"),
        ("allPlugins", "access_all_plugins_checkbox", "Access All Plug-Ins"),
        ("connectRemotely", "connect_remotely_checkbox", "Connect Remotely"),
    )),
    ("Properties", (
        ("viewProps", "view_properties_checkbox", "View Properties"),
        ("editProps", "edit_properties_checkbox", "Edit Properties"),
    )),
    ("Feeds", (
        ("viewFeeds", "view_feeds_checkbox", "View Feeds"),
        ("subscribeFeeds", "subscribe_feeds_checkbox", "Feeds Subscribe"),
        ("postToFeed", "post_to_feed_checkbox", "Post to Feed"),
    )),
    ("Messages", (
        ("viewMessages", "view_messages_checkbox", "View Messages"),
        ("postMessages", "post_messages_checkbox", "Post Messages"),
    )),
    ("Users", (
        ("viewUsers", "view_users_checkbox", "View Users"),
        ("userLookup", "user_lookup_checkbox", "User Lookup"),
        ("sixDegrees", "six_degrees_checkbox", "Six Degrees"),
    )),
    ("Chat Rooms", (
        ("chatRooms", "chat_rooms_checkbox", "Chat Rooms"),
    )),
    ("Files", (
        ("uploadFiles", "upload_files_checkbox", "Upload Files"),
        ("downloadFiles", "download_files_checkbox", "Download Files"),
        ("viewFiles", "view_files_checkbox", "View Files"),
    )),
)


class RolePermissionGroup(QtWidgets.QWidget):
    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.setObjectName("role_permission_group")
        self.heading = QtWidgets.QLabel(title, self)
        heading_font = self.heading.font()
        heading_font.setBold(True)
        self.heading.setFont(heading_font)
        self.permission_layout = QtWidgets.QGridLayout(self)
        self.permission_layout.setContentsMargins(0, 0, 0, 0)
        self.permission_layout.setHorizontalSpacing(16)
        self.permission_layout.setVerticalSpacing(6)
        self.permission_layout.setColumnStretch(0, 1)
        self.permission_layout.setColumnStretch(1, 1)
        self.permission_layout.addWidget(self.heading, 0, 0, 1, 2)

    def update_minimum_size(self):
        for row in range(1, self.permission_layout.rowCount()):
            row_height = max(
                self.permission_layout.itemAtPosition(row, column).sizeHint().height()
                for column in range(self.permission_layout.columnCount())
                if self.permission_layout.itemAtPosition(row, column) is not None)
            self.permission_layout.setRowMinimumHeight(row, row_height + 1)
        self.setMinimumSize(self.permission_layout.sizeHint())


class RoleEditDialog(QtWidgets.QDialog):
    PERMISSION_GROUPS = ROLE_PERMISSION_GROUPS
    PERMISSIONS = tuple(permission for _, permissions in ROLE_PERMISSION_GROUPS for permission in permissions)

    def __init__(self, plugins, role=None, existing_names=None, parent=None):
        super().__init__(parent)
        self.role = role
        self.plugins = plugins or {}
        self.existing_names = existing_names or set()
        self.unknown_plugin_ids = []
        self.setWindowTitle("Edit Role" if role is not None else "New Role")

        layout = QtWidgets.QVBoxLayout(self)
        form = QtWidgets.QFormLayout()
        self.name_input = QtWidgets.QLineEdit(self)
        self.enabled_checkbox = QtWidgets.QCheckBox(self)
        form.addRow("Name:", self.name_input)
        form.addRow("Enabled:", self.enabled_checkbox)
        layout.addLayout(form)

        layout.addWidget(QtWidgets.QLabel("Access Modifiers:", self))
        permissions = QtWidgets.QGridLayout()
        permissions.setHorizontalSpacing(24)
        permissions.setVerticalSpacing(10)
        for index, (group_name, group_permissions) in enumerate(self.PERMISSION_GROUPS):
            group_box = RolePermissionGroup(group_name, self)
            group_layout = group_box.permission_layout
            for permission_index, (_, attribute, text) in enumerate(group_permissions):
                checkbox = QtWidgets.QCheckBox(text, group_box)
                checkbox.setSizePolicy(QtWidgets.QSizePolicy.Policy.Fixed, QtWidgets.QSizePolicy.Policy.Fixed)
                setattr(self, attribute, checkbox)
                group_layout.addWidget(checkbox, 1 + permission_index // 2, permission_index % 2)
            group_box.update_minimum_size()
            permissions.addWidget(group_box, index // 2, index % 2, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        layout.addLayout(permissions)

        limits = QtWidgets.QFormLayout()
        self.limit_connection_time_checkbox = QtWidgets.QCheckBox("Limit Connection Time", self)
        self.minutes_per_connection_input = QtWidgets.QLineEdit(self)
        self.limit_daily_connections_checkbox = QtWidgets.QCheckBox("Limit Daily Connections", self)
        self.daily_connections_input = QtWidgets.QLineEdit(self)
        limits.addRow(self.limit_connection_time_checkbox)
        time_limit = QtWidgets.QHBoxLayout()
        time_limit.addWidget(self.minutes_per_connection_input)
        time_limit.addWidget(QtWidgets.QLabel("minutes", self))
        limits.addRow("Time Limit Per Connection:", time_limit)
        limits.addRow(self.limit_daily_connections_checkbox)
        limits.addRow("Max Daily Connections:", self.daily_connections_input)
        layout.addLayout(limits)

        plugin_layout = QtWidgets.QGridLayout()
        self.accessible_plugins_list = QtWidgets.QListWidget(self)
        self.unaccessible_plugins_list = QtWidgets.QListWidget(self)
        self.access_plugin_add_button = ListItemMoverButton(
            self, self.unaccessible_plugins_list, self.accessible_plugins_list)
        self.access_plugin_add_button.setText("<<")
        self.access_plugin_remove_button = ListItemMoverButton(
            self, self.accessible_plugins_list, self.unaccessible_plugins_list)
        self.access_plugin_remove_button.setText(">>")
        plugin_layout.addWidget(QtWidgets.QLabel("Accessible Plug-Ins:", self), 0, 0)
        plugin_layout.addWidget(QtWidgets.QLabel("Available Plug-Ins:", self), 0, 2)
        plugin_layout.addWidget(self.accessible_plugins_list, 1, 0)
        plugin_buttons = QtWidgets.QVBoxLayout()
        plugin_buttons.setSpacing(0)
        plugin_buttons.addWidget(self.access_plugin_add_button)
        plugin_buttons.addWidget(self.access_plugin_remove_button)
        plugin_buttons.addStretch()
        plugin_layout.addLayout(plugin_buttons, 1, 1)
        plugin_layout.addWidget(self.unaccessible_plugins_list, 1, 2)
        plugin_layout.setColumnStretch(0, 1)
        plugin_layout.setColumnStretch(2, 1)
        layout.addLayout(plugin_layout)

        accessible_ids = role.accessiblePlugins if role is not None else []
        for plugin_id, plugin in self.plugins.items():
            item = QListWidgetItem(build_id_name_label(plugin.id, plugin.name))
            if plugin_id in accessible_ids:
                self.accessible_plugins_list.addItem(item)
            else:
                self.unaccessible_plugins_list.addItem(item)

        if role is not None:
            self.unknown_plugin_ids = [plugin_id for plugin_id in accessible_ids if plugin_id not in self.plugins]
            self.name_input.setText(role.name)
            self.enabled_checkbox.setChecked(bool(role.enabled))
            for field, attribute, _ in self.PERMISSIONS:
                getattr(self, attribute).setChecked(bool(getattr(role, field)))
            self.limit_connection_time_checkbox.setChecked(bool(role.limitConnTime))
            self.minutes_per_connection_input.setText(role.minutesLimit or "")
            self.limit_daily_connections_checkbox.setChecked(bool(role.limitDailyConns))
            self.daily_connections_input.setText(role.maxDailyConns or "")

        self.error_label = QtWidgets.QLabel(self)
        self.error_label.setStyleSheet("color: red")
        layout.addWidget(self.error_label)
        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Save | QtWidgets.QDialogButtonBox.StandardButton.Cancel, parent=self)
        buttons.accepted.connect(self.validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        layout.setSizeConstraint(QtWidgets.QLayout.SizeConstraint.SetMinimumSize)

    def validate_and_accept(self):
        name = self.name_input.text()
        if not name:
            self.error_label.setText("Name is required.")
            return
        if name in self.existing_names:
            self.error_label.setText("Role name already exists.")
            return
        self.accept()

    def to_role(self):
        if self.role is not None:
            role = deepcopy(self.role)
        else:
            role = RoleBuilder().with_date_created(get_now_timestamp()).build()
        role.name = self.name_input.text()
        role.enabled = self.enabled_checkbox.isChecked()
        for field, attribute, _ in self.PERMISSIONS:
            setattr(role, field, getattr(self, attribute).isChecked())
        role.limitConnTime = self.limit_connection_time_checkbox.isChecked()
        role.minutesLimit = self.minutes_per_connection_input.text()
        role.limitDailyConns = self.limit_daily_connections_checkbox.isChecked()
        role.maxDailyConns = self.daily_connections_input.text()
        role.accessiblePlugins = self.unknown_plugin_ids + [
            extract_id_from_label(self.accessible_plugins_list.item(index).text())
            for index in range(self.accessible_plugins_list.count())
        ]
        return role
