# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

"""Editors for user and role records stored in the server database."""
from PyQt6 import QtCore, QtWidgets

from server_manager.runtime import ROLE_BOOLEAN_FIELDS, hash_password


def _label(text):
    label = QtWidgets.QLabel(text)
    label.setWordWrap(True)
    label.setTextFormat(QtCore.Qt.TextFormat.PlainText)
    return label


class UserEditorDialog(QtWidgets.QDialog):
    def __init__(self, roles, existing=None, parent=None):
        super().__init__(parent)
        self.existing = existing or {}
        self.setWindowTitle("Edit user" if existing else "Add user")
        self.resize(520, 600)
        layout = QtWidgets.QVBoxLayout(self)
        form = QtWidgets.QFormLayout()
        self.first_name = QtWidgets.QLineEdit(str(self.existing.get("firstName", "")))
        self.last_name = QtWidgets.QLineEdit(str(self.existing.get("lastName", "")))
        self.password = QtWidgets.QLineEdit()
        self.password.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
        self.password.setPlaceholderText("Leave blank to keep the current password" if existing else "Required")
        self.ip_address = QtWidgets.QLineEdit(str(self.existing.get("ipAddress", "")))
        for label, field in (("First name", self.first_name), ("Last name", self.last_name),
                             ("Password", self.password), ("IP address", self.ip_address)):
            form.addRow(label, field)
        layout.addLayout(form)

        flags = QtWidgets.QGroupBox("Account status")
        flag_layout = QtWidgets.QVBoxLayout(flags)
        self.exclude_lookup = QtWidgets.QCheckBox("Hide from user lookup")
        self.banned = QtWidgets.QCheckBox("Banned")
        self.blacklisted = QtWidgets.QCheckBox("Blacklisted")
        for field, key in ((self.exclude_lookup, "excludeFromLookup"),
                           (self.banned, "banned"), (self.blacklisted, "blackListed")):
            field.setChecked(bool(self.existing.get(key, False)))
            flag_layout.addWidget(field)
        layout.addWidget(flags)

        role_group = QtWidgets.QGroupBox("Assigned roles")
        role_layout = QtWidgets.QVBoxLayout(role_group)
        scroll = QtWidgets.QScrollArea(role_group)
        scroll.setWidgetResizable(True)
        role_body = QtWidgets.QWidget()
        role_body_layout = QtWidgets.QVBoxLayout(role_body)
        assigned = {str(role_id) for role_id in self.existing.get("assignedRoleIds", [])}
        self.role_checks = []
        for role in roles:
            role_id = str(role["id"])
            check = QtWidgets.QCheckBox(str(role["role"].get("name") or role["property_name"]))
            check.setProperty("roleId", role_id)
            check.setChecked(role_id in assigned)
            role_body_layout.addWidget(check)
            self.role_checks.append(check)
        if not roles:
            role_body_layout.addWidget(_label("No roles are available yet."))
        role_body_layout.addStretch()
        scroll.setWidget(role_body)
        role_layout.addWidget(scroll)
        layout.addWidget(role_group, 1)

        self.error = _label("")
        self.error.setStyleSheet("color: #b3261e")
        layout.addWidget(self.error)
        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Save | QtWidgets.QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.user = None

    def accept(self):
        first = self.first_name.text().strip()
        last = self.last_name.text().strip()
        if not first or not last:
            self.error.setText("Enter both a first and last name.")
            return
        password = self.password.text().strip()
        password_hash = str(self.existing.get("passwordHash", ""))
        if password:
            password_hash = hash_password(password)
        elif not password_hash:
            self.error.setText("A password is required for a new user.")
            return
        self.user = dict(self.existing)
        self.user.update({
            "firstName": first,
            "lastName": last,
            "passwordHash": password_hash,
            "ipAddress": self.ip_address.text().strip(),
            "firstLogIn": str(self.existing.get("firstLogIn") or ""),
            "lastLogIn": str(self.existing.get("lastLogIn") or ""),
            "excludeFromLookup": self.exclude_lookup.isChecked(),
            "banned": self.banned.isChecked(),
            "blackListed": self.blacklisted.isChecked(),
            "assignedRoleIds": [check.property("roleId") for check in self.role_checks if check.isChecked()],
        })
        super().accept()


class RoleEditorDialog(QtWidgets.QDialog):
    def __init__(self, existing=None, parent=None):
        super().__init__(parent)
        self.existing = dict(existing or {})
        self.setWindowTitle("Edit role" if existing else "Add role")
        self.resize(660, 700)
        layout = QtWidgets.QVBoxLayout(self)
        form = QtWidgets.QFormLayout()
        self.name = QtWidgets.QLineEdit(str(self.existing.get("name", "")))
        self.date_created = QtWidgets.QLineEdit(str(self.existing.get("dateCreated", "")))
        form.addRow("Role name", self.name)
        form.addRow("Date created", self.date_created)
        layout.addLayout(form)

        permissions = QtWidgets.QGroupBox("Permissions")
        grid = QtWidgets.QGridLayout(permissions)
        self.permission_checks = {}
        labels = {
            "enabled": "Role enabled",
            "superAdmin": "Super administrator",
            "viewProps": "View system properties",
            "editProps": "Edit system properties",
            "viewFeeds": "View message boards",
            "subscribeFeeds": "Subscribe to message boards",
            "viewMessages": "View messages",
            "postMessages": "Post messages",
            "viewUsers": "View users",
            "chatRooms": "Chat rooms",
            "sixDegrees": "Six Degrees",
            "userLookup": "Search for users",
            "allPlugins": "Access all plugins",
            "connectRemotely": "Connect remotely",
            "limitConnTime": "Limit connection time",
            "limitDailyConns": "Limit daily connections",
        }
        for index, key in enumerate(ROLE_BOOLEAN_FIELDS):
            check = QtWidgets.QCheckBox(labels.get(key, key))
            check.setChecked(bool(self.existing.get(key, key == "enabled")))
            grid.addWidget(check, index // 2, index % 2)
            self.permission_checks[key] = check
        layout.addWidget(permissions)

        limits = QtWidgets.QGroupBox("Connection limits and plugins")
        limits_form = QtWidgets.QFormLayout(limits)
        self.minutes_limit = QtWidgets.QLineEdit(str(self.existing.get("minutesLimit", "")))
        self.minutes_left = QtWidgets.QLineEdit(str(self.existing.get("minutesLeft", "")))
        self.daily_limit = QtWidgets.QLineEdit(str(self.existing.get("maxDailyConns", "")))
        self.plugins = QtWidgets.QLineEdit(
            ", ".join(str(plugin) for plugin in self.existing.get("accessiblePluginIds", [])))
        self.plugins.setPlaceholderText("Plugin IDs separated by commas")
        limits_form.addRow("Connection time limit (minutes)", self.minutes_limit)
        limits_form.addRow("Connection time remaining", self.minutes_left)
        limits_form.addRow("Maximum daily connections", self.daily_limit)
        limits_form.addRow("Accessible plugin IDs", self.plugins)
        layout.addWidget(limits)
        self.error = _label("")
        self.error.setStyleSheet("color: #b3261e")
        layout.addWidget(self.error)
        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Save | QtWidgets.QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.role = None

    def accept(self):
        name = self.name.text().strip()
        if not name:
            self.error.setText("Enter a role name.")
            return
        self.role = dict(self.existing)
        self.role.update({key: check.isChecked() for key, check in self.permission_checks.items()})
        self.role.update({
            "name": name,
            "dateCreated": self.date_created.text().strip(),
            "minutesLimit": self.minutes_limit.text().strip(),
            "minutesLeft": self.minutes_left.text().strip(),
            "maxDailyConns": self.daily_limit.text().strip(),
            "accessiblePluginIds": [item.strip() for item in self.plugins.text().split(",") if item.strip()],
        })
        super().accept()
