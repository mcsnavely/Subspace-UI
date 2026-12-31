# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import datetime

from PyQt6 import QtGui, QtWidgets
from PyQt6.QtCore import Qt, pyqtSlot

from PyQt6.QtWidgets import QListWidgetItem

from view.custom_ui_components.admin.user_edit_dialog import UserEditDialog
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout
from view.custom_ui_components.custom_ui_controls.compact_layout import compact_layout


class UsersTab(QtWidgets.QWidget):

    def __init__(self, tab_widget, admin_controller):
        super().__init__()
        self.__controller = admin_controller
        self.__controller.user_save_completed.connect(self.user_save_completed)
        self.roles = None
        self.users = None
        self.selected_user_id = None

        self.setObjectName("users_tab")
        tab_widget.addTab(self, "Users")

        user_selection_box = QtWidgets.QComboBox(self)
        self.user_selection_box = user_selection_box
        user_selection_box.setObjectName("user_selection_box")
        user_selection_box.currentIndexChanged.connect(self.user_selection_changed)

        user_info_group = QtWidgets.QGroupBox(self)
        user_info_group.setObjectName("user_info_group")
        user_info_group.setTitle("User Info")

        user_id_label = QtWidgets.QLabel(user_info_group)
        user_id_label.setObjectName("user_id_label")
        user_id_label.setText("User Id: ")

        first_name_label = QtWidgets.QLabel(user_info_group)
        first_name_label.setObjectName("first_name_label")
        first_name_label.setText("First Name: ")

        last_name_label = QtWidgets.QLabel(user_info_group)
        last_name_label.setObjectName("last_name_label")
        last_name_label.setText("Last Name: ")

        assigned_roles_label = QtWidgets.QLabel(user_info_group)
        assigned_roles_label.setObjectName("assigned_roles_label")
        assigned_roles_label.setText("Assigned Roles: ")

        ip_address_label = QtWidgets.QLabel(user_info_group)
        ip_address_label.setObjectName("ip_address_label")
        ip_address_label.setText("IP Address: ")

        assigned_roles_list = QtWidgets.QListWidget(user_info_group)
        self.assigned_roles_list = assigned_roles_list
        assigned_roles_list.setObjectName("assigned_roles_list")

        exclude_from_lookup_label = QtWidgets.QLabel(user_info_group)
        exclude_from_lookup_label.setObjectName("exclude_from_lookup_label")
        exclude_from_lookup_label.setText("Exclude User from Lookup Results: ")

        first_log_in_label = QtWidgets.QLabel(user_info_group)
        first_log_in_label.setObjectName("first_log_in_label")
        first_log_in_label.setText("First Log In: ")

        last_log_in_label = QtWidgets.QLabel(user_info_group)
        last_log_in_label.setObjectName("last_log_in_label")
        last_log_in_label.setText("Last Log In: ")

        password_label = QtWidgets.QLabel(user_info_group)
        password_label.setObjectName("password_label")
        password_label.setText("Password Hash: ")

        password_hash_label = QtWidgets.QPlainTextEdit(user_info_group)
        self.password_hash_label = password_hash_label
        password_hash_label.setObjectName("password_hash_label")
        password_hash_label.setReadOnly(True)
        password_hash_label.setAccessibleName("Password hash")

        first_log_in_value_label = QtWidgets.QLabel(user_info_group)
        self.first_log_in_value_label = first_log_in_value_label
        first_log_in_value_label.setObjectName("first_log_in_value_label")
        first_log_in_value_label.setText("Never")

        last_log_in_value_label = QtWidgets.QLabel(user_info_group)
        self.last_log_in_value_label = last_log_in_value_label
        last_log_in_value_label.setObjectName("last_log_in_value_label")
        last_log_in_value_label.setText("Never")

        banned_label = QtWidgets.QLabel(user_info_group)
        banned_label.setObjectName("banned_label")
        banned_label.setText("Banned: ")

        exclude_from_lookup_checkbox = QtWidgets.QCheckBox(user_info_group)
        self.exclude_from_lookup_checkbox = exclude_from_lookup_checkbox
        exclude_from_lookup_checkbox.setText("")
        exclude_from_lookup_checkbox.setObjectName("exclude_from_lookup_checkbox")

        banned_checkbox = QtWidgets.QCheckBox(user_info_group)
        self.banned_checkbox = banned_checkbox
        banned_checkbox.setText("")
        banned_checkbox.setObjectName("banned_checkbox")

        ip_address_value_label = QtWidgets.QLabel(user_info_group)
        self.ip_address_value_label = ip_address_value_label
        ip_address_value_label.setObjectName("ip_address_value_label")
        ip_address_value_label.setText("127.0.0.1")

        first_name_text = QtWidgets.QPlainTextEdit(user_info_group)
        self.first_name_text = first_name_text
        first_name_text.setObjectName("first_name_text")

        last_name_text = QtWidgets.QPlainTextEdit(user_info_group)
        self.last_name_text = last_name_text
        last_name_text.setObjectName("last_name_text")

        black_listed_label = QtWidgets.QLabel(user_info_group)
        black_listed_label.setObjectName("black_listed_label")
        black_listed_label.setText("Black Listed: ")

        black_listed_checkbox = QtWidgets.QCheckBox(user_info_group)
        self.black_listed_checkbox = black_listed_checkbox
        black_listed_checkbox.setText("")
        black_listed_checkbox.setObjectName("black_listed_checkbox")

        user_id_value_label = QtWidgets.QLabel(user_info_group)
        self.user_id_value_label = user_id_value_label
        user_id_value_label.setObjectName("user_id_value_label")
        user_id_value_label.setText("Unknown")

        horizontal_layout_widget = QtWidgets.QWidget(self)
        horizontal_layout_widget.setObjectName("horizontalLayoutWidget")

        horizontal_layout = ButtonFlowLayout(horizontal_layout_widget)
        horizontal_layout.setContentsMargins(0, 0, 0, 0)
        horizontal_layout.setObjectName("horizontalLayout")

        submit_button = QtWidgets.QPushButton(horizontal_layout_widget)
        self.submit_button = submit_button
        submit_button.setObjectName("submit_button")
        horizontal_layout.addWidget(submit_button)
        submit_button.setText("Edit User")
        submit_button.setEnabled(False)
        submit_button.clicked.connect(self.edit_user)

        new_user_button = QtWidgets.QPushButton(horizontal_layout_widget)
        self.new_user_button = new_user_button
        new_user_button.setObjectName("new_user_button")
        horizontal_layout.addWidget(new_user_button)
        new_user_button.setText("New User")
        new_user_button.clicked.connect(self.add_user)

        delete_user_button = QtWidgets.QPushButton(horizontal_layout_widget)
        self.delete_user_button = delete_user_button
        delete_user_button.setObjectName("delete_user_button")
        horizontal_layout.addWidget(delete_user_button)
        delete_user_button.setText("Delete User")
        delete_user_button.setEnabled(False)
        delete_user_button.clicked.connect(self.delete_user)

        total_users_label = QtWidgets.QLabel(self)
        total_users_label.setObjectName("total_users_label")
        total_users_label.setText("Total Users: ")

        total_users_value_label = QtWidgets.QLabel(self)
        self.total_users_value_label = total_users_value_label
        total_users_value_label.setObjectName("total_users_value_label")
        total_users_value_label.setText("0")

        layout = QtWidgets.QVBoxLayout(self)
        layout.addWidget(user_selection_box)
        layout.addWidget(horizontal_layout_widget)
        layout.addWidget(user_info_group, 1)
        group_layout = QtWidgets.QVBoxLayout(user_info_group)
        group_layout.setContentsMargins(8, 8, 8, 8)
        group_layout.setSpacing(6)
        form = QtWidgets.QFormLayout()
        form.setVerticalSpacing(4)
        form.setFieldGrowthPolicy(QtWidgets.QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        for label, field in ((user_id_label, user_id_value_label),
                             (ip_address_label, ip_address_value_label),
                             (first_name_label, first_name_text),
                             (last_name_label, last_name_text),
                             (exclude_from_lookup_label, exclude_from_lookup_checkbox),
                             (banned_label, banned_checkbox),
                             (black_listed_label, black_listed_checkbox),
                             (password_label, password_hash_label),
                             (first_log_in_label, first_log_in_value_label),
                             (last_log_in_label, last_log_in_value_label)):
            form.addRow(label, field)
        for checkbox in (exclude_from_lookup_checkbox, banned_checkbox, black_listed_checkbox):
            checkbox.setSizePolicy(QtWidgets.QSizePolicy.Policy.Fixed, QtWidgets.QSizePolicy.Policy.Fixed)
            checkbox.setEnabled(False)
        first_name_text.setReadOnly(True)
        last_name_text.setReadOnly(True)
        assigned_roles_list.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.NoSelection)
        assigned_roles_list.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        assigned_roles_list.setDragDropMode(QtWidgets.QAbstractItemView.DragDropMode.NoDragDrop)
        group_layout.addLayout(form)
        first_name_text.setMaximumHeight(36)
        last_name_text.setMaximumHeight(36)
        password_hash_label.setWordWrapMode(QtGui.QTextOption.WrapMode.WrapAnywhere)
        password_hash_label.setMaximumHeight(password_hash_label.fontMetrics().lineSpacing() * 2 + 10)
        password_hash_label.setMinimumWidth(0)
        password_hash_label.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)
        ip_address_value_label.setWordWrap(False)
        for value_label in (user_id_value_label, ip_address_value_label,
                            first_log_in_value_label, last_log_in_value_label):
            value_label.setSizePolicy(QtWidgets.QSizePolicy.Policy.Fixed, QtWidgets.QSizePolicy.Policy.Fixed)
            value_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            value_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        group_layout.addWidget(assigned_roles_label)
        group_layout.addWidget(assigned_roles_list, 1)
        assigned_roles_list.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Expanding)
        assigned_roles_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        assigned_roles_list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        totals = QtWidgets.QHBoxLayout()
        totals.addWidget(total_users_label)
        totals.addWidget(total_users_value_label)
        totals.addStretch()
        layout.addLayout(totals)
        compact_layout(self)

        self.__controller.roles_model.roles_model_changed.connect(self.roles_change)
        self.__controller.get_roles()

        self.__controller.users_model.user_model_changed.connect(self.users_change)
        self.get_users()

    @pyqtSlot()
    def roles_change(self):
        new_roles = self.__controller.roles_model.contents
        # remove the deleted role(s) from all users
        if self.roles is not None and len(self.roles) > 0 and len(self.roles) > len(new_roles):
            for key in set(self.roles) - set(new_roles):
                print("removing role key " + key + " from all users")
                if self.users is not None:
                    for user in self.users:
                        if key in user.assignedRoleIds:
                            user.assignedRoleIds.remove(key)
                            self.__controller.update_user(user)

        self.roles = new_roles
        self.user_selection_changed()

    def user_selection_changed(self):
        selected_index = self.user_selection_box.currentIndex()
        if not self.users or selected_index < 0 or selected_index >= len(self.users):
            self.clear_user_ui()
            return

        selected_user = self.users[selected_index]
        self.selected_user_id = selected_user.id
        self.submit_button.setEnabled(True)
        self.delete_user_button.setEnabled(True)

        self.user_id_value_label.setText(selected_user.id)
        self.first_name_text.setPlainText(selected_user.firstName)
        self.last_name_text.setPlainText(selected_user.lastName)
        self.ip_address_value_label.setText(selected_user.ipAddress)
        self.password_hash_label.setPlainText(selected_user.passwordHash)

        for value, label in ((selected_user.firstLogIn, self.first_log_in_value_label),
                             (selected_user.lastLogIn, self.last_log_in_value_label)):
            label.clear()
            if value:
                try:
                    label.setText(str(datetime.datetime.fromtimestamp(int(value))))
                except (OSError, ValueError, TypeError, OverflowError):
                    try:
                        timestamp = datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
                        label.setText(str(timestamp.astimezone().replace(tzinfo=None)))
                    except (OSError, ValueError, TypeError, AttributeError, OverflowError):
                        label.setText("Unknown")

        self.exclude_from_lookup_checkbox.setChecked(bool(selected_user.excludeFromLookup))
        self.black_listed_checkbox.setChecked(bool(selected_user.blackListed))
        self.banned_checkbox.setChecked(bool(selected_user.banned))

        self.assigned_roles_list.clear()
        for role_id in selected_user.assignedRoleIds:
            role = (self.roles or {}).get(role_id)
            text = "{}: {}".format(role.id, role.name) if role is not None else str(role_id)
            item = QListWidgetItem(text)
            item.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.assigned_roles_list.addItem(item)

    def get_users(self):
        self.__controller.get_users()

    @pyqtSlot()
    def users_change(self):
        users = self.__controller.users_model.contents or []
        user_names = []
        for user in users:
            user_names.append(user.id + " : " + user.firstName + " " + user.lastName)

        self.users = users
        selected_user_id = self.selected_user_id
        self.user_selection_box.blockSignals(True)
        self.user_selection_box.clear()
        self.user_selection_box.addItems(user_names)
        selected_index = next(
            (index for index, user in enumerate(users) if user.id == selected_user_id),
            0 if users else -1)
        self.user_selection_box.setCurrentIndex(selected_index)
        self.user_selection_box.blockSignals(False)
        self.total_users_value_label.setText(str(len(users)))
        self.user_selection_changed()

    def clear_user_ui(self):
        self.selected_user_id = None
        self.submit_button.setEnabled(False)
        self.delete_user_button.setEnabled(False)
        self.total_users_value_label.setText("0")
        self.user_id_value_label.clear()
        self.first_name_text.clear()
        self.last_name_text.clear()
        self.ip_address_value_label.clear()
        self.first_log_in_value_label.clear()
        self.last_log_in_value_label.clear()
        self.exclude_from_lookup_checkbox.setChecked(False)
        self.password_hash_label.clear()
        self.banned_checkbox.setChecked(False)
        self.black_listed_checkbox.setChecked(False)
        self.assigned_roles_list.clear()
        self.user_selection_box.clear()

    def add_user(self):
        existing_names = {
            (user.firstName, user.lastName) for user in (self.users or [])
        }
        dialog = UserEditDialog(self.roles, existing_names=existing_names, parent=self)
        if dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted:
            self.__controller.add_user(dialog.to_user())

    def user_save_completed(self, success, error):
        if not success:
            QtWidgets.QMessageBox.warning(self, "Unable to save user", error)

    def edit_user(self):
        selected_index = self.user_selection_box.currentIndex()
        if not self.users or selected_index < 0 or selected_index >= len(self.users):
            return
        selected_user = self.users[selected_index]
        dialog = UserEditDialog(self.roles, user=selected_user, parent=self)
        if dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted:
            self.__controller.update_user(dialog.to_user())

    def delete_user(self):
        if self.selected_user_id is not None:
            self.__controller.delete_user(self.selected_user_id)
