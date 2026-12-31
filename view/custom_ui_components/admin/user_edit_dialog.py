# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from copy import deepcopy

from PyQt6 import QtWidgets
from PyQt6.QtWidgets import QListWidgetItem

from controller.data_transfer_objects.user_model import User, UserBuilder
from view.custom_ui_components.custom_ui_controls.list_item_mover_button import ListItemMoverButton


class UserEditDialog(QtWidgets.QDialog):
    def __init__(self, roles, user=None, existing_names=None, parent=None):
        super().__init__(parent)
        self.user = user
        self.roles = roles or {}
        self.existing_names = existing_names or set()
        self.unknown_role_ids = []
        self.setWindowTitle("Edit User" if user is not None else "New User")

        layout = QtWidgets.QVBoxLayout(self)
        form = QtWidgets.QFormLayout()
        self.first_name_input = QtWidgets.QLineEdit(self)
        self.last_name_input = QtWidgets.QLineEdit(self)
        self.password_input = QtWidgets.QLineEdit(self)
        self.password_input.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
        self.password_input.setAccessibleName("Plain-text password")
        self.password_input.setPlaceholderText(
            "Leave blank to keep the current password" if user is not None else "Optional")
        self.exclude_from_lookup_checkbox = QtWidgets.QCheckBox(self)
        self.banned_checkbox = QtWidgets.QCheckBox(self)
        self.black_listed_checkbox = QtWidgets.QCheckBox(self)
        form.addRow("First Name:", self.first_name_input)
        form.addRow("Last Name:", self.last_name_input)
        form.addRow("Password:", self.password_input)
        form.addRow("Exclude User from Lookup Results:", self.exclude_from_lookup_checkbox)
        form.addRow("Banned:", self.banned_checkbox)
        form.addRow("Black Listed:", self.black_listed_checkbox)
        layout.addLayout(form)

        role_layout = QtWidgets.QGridLayout()
        self.assigned_roles_list = QtWidgets.QListWidget(self)
        self.unassigned_roles_list = QtWidgets.QListWidget(self)
        assign_button = ListItemMoverButton(self, self.unassigned_roles_list, self.assigned_roles_list)
        self.assign_role_button = assign_button
        assign_button.setText("<<")
        unassign_button = ListItemMoverButton(self, self.assigned_roles_list, self.unassigned_roles_list)
        self.unassign_role_button = unassign_button
        unassign_button.setText(">>")
        role_layout.addWidget(QtWidgets.QLabel("Assigned Roles:", self), 0, 0)
        role_layout.addWidget(QtWidgets.QLabel("Available Roles:", self), 0, 2)
        role_layout.addWidget(self.assigned_roles_list, 1, 0)
        role_buttons = QtWidgets.QVBoxLayout()
        role_buttons.setSpacing(0)
        role_buttons.addWidget(assign_button)
        role_buttons.addWidget(unassign_button)
        role_buttons.addStretch()
        role_layout.addLayout(role_buttons, 1, 1)
        role_layout.addWidget(self.unassigned_roles_list, 1, 2)
        role_layout.setColumnStretch(0, 1)
        role_layout.setColumnStretch(2, 1)
        layout.addLayout(role_layout)

        for role_id, role in self.roles.items():
            item = QListWidgetItem("{}: {}".format(role.id, role.name))
            if user is not None and role_id in user.assignedRoleIds:
                self.assigned_roles_list.addItem(item)
            else:
                self.unassigned_roles_list.addItem(item)
        if user is not None:
            self.unknown_role_ids = [role_id for role_id in user.assignedRoleIds if role_id not in self.roles]
            self.first_name_input.setText(user.firstName)
            self.last_name_input.setText(user.lastName)
            self.exclude_from_lookup_checkbox.setChecked(bool(user.excludeFromLookup))
            self.banned_checkbox.setChecked(bool(user.banned))
            self.black_listed_checkbox.setChecked(bool(user.blackListed))

        self.error_label = QtWidgets.QLabel(self)
        self.error_label.setStyleSheet("color: red")
        layout.addWidget(self.error_label)
        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Save | QtWidgets.QDialogButtonBox.StandardButton.Cancel, parent=self)
        buttons.accepted.connect(self.validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.setMinimumSize(480, 400)

    def validate_and_accept(self):
        first_name = self.first_name_input.text()
        last_name = self.last_name_input.text()
        if not first_name:
            self.error_label.setText("First Name is required.")
            return
        if not last_name:
            self.error_label.setText("Last Name is required.")
            return
        if self.user is None and (first_name, last_name) in self.existing_names:
            self.error_label.setText("First/last name already exists.")
            return
        self.accept()

    def to_user(self):
        user = deepcopy(self.user) if self.user is not None else User()
        user.firstName = self.first_name_input.text()
        user.lastName = self.last_name_input.text()
        if self.password_input.text():
            user.passwordHash = UserBuilder.hash_password(self.password_input.text())
        user.excludeFromLookup = self.exclude_from_lookup_checkbox.isChecked()
        user.banned = self.banned_checkbox.isChecked()
        user.blackListed = self.black_listed_checkbox.isChecked()
        user.assignedRoleIds = self.unknown_role_ids + [
            self.assigned_roles_list.item(index).text().split(":", 1)[0].strip()
            for index in range(self.assigned_roles_list.count())
        ]
        return user
