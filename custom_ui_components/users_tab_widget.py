import base64
import json

from PyQt5 import QtWidgets, QtCore

from PyQt5.QtWidgets import QListWidgetItem

from data_transfer_objects.user_model import UserBuilder


class UsersTab(QtWidgets.QWidget):

    def __init__(self, tab_widget, service):
        super().__init__()
        self.service = service

        self.setObjectName("users_tab")
        tab_widget.addTab(self, "Users")

        user_selection_box = QtWidgets.QComboBox(self)
        self.user_selection_box = user_selection_box
        user_selection_box.setGeometry(QtCore.QRect(10, 70, 501, 22))
        user_selection_box.setObjectName("user_selection_box")
        user_selection_box.currentIndexChanged.connect(self.user_selection_changed)

        user_info_group = QtWidgets.QGroupBox(self)
        user_info_group.setGeometry(QtCore.QRect(9, 139, 931, 531))
        user_info_group.setObjectName("user_info_group")
        user_info_group.setTitle("User Info")

        user_id_label = QtWidgets.QLabel(user_info_group)
        user_id_label.setGeometry(QtCore.QRect(20, 40, 60, 16))
        user_id_label.setObjectName("user_id_label")
        user_id_label.setText("User Id: ")

        first_name_label = QtWidgets.QLabel(user_info_group)
        first_name_label.setGeometry(QtCore.QRect(20, 70, 81, 16))
        first_name_label.setObjectName("first_name_label")
        first_name_label.setText("First Name: ")

        last_name_label = QtWidgets.QLabel(user_info_group)
        last_name_label.setGeometry(QtCore.QRect(390, 70, 81, 16))
        last_name_label.setObjectName("last_name_label")
        last_name_label.setText("Last Name: ")

        assigned_roles_label = QtWidgets.QLabel(user_info_group)
        assigned_roles_label.setGeometry(QtCore.QRect(20, 280, 111, 16))
        assigned_roles_label.setObjectName("assigned_roles_label")
        assigned_roles_label.setText("Assigned Roles: ")

        ip_address_label = QtWidgets.QLabel(user_info_group)
        ip_address_label.setGeometry(QtCore.QRect(390, 40, 91, 16))
        ip_address_label.setObjectName("ip_address_label")
        ip_address_label.setText("IP Address: ")

        assigned_roles_list = QtWidgets.QListWidget(user_info_group)
        self.assigned_roles_list = assigned_roles_list
        assigned_roles_list.setGeometry(QtCore.QRect(30, 310, 341, 192))
        assigned_roles_list.setObjectName("assigned_roles_list")
        assigned_roles_list.currentRowChanged.connect(self.assigned_roles_selection_changed)

        vertical_layout_widget = QtWidgets.QWidget(user_info_group)
        vertical_layout_widget.setGeometry(QtCore.QRect(400, 310, 121, 71))
        vertical_layout_widget.setObjectName("verticalLayoutWidget")

        vertical_layout = QtWidgets.QVBoxLayout(vertical_layout_widget)
        vertical_layout.setContentsMargins(0, 0, 0, 0)
        vertical_layout.setObjectName("verticalLayout")

        assign_role_button = QtWidgets.QPushButton(vertical_layout_widget)
        self.assign_role_button = assign_role_button
        assign_role_button.setObjectName("assign_role_button")
        vertical_layout.addWidget(assign_role_button)
        assign_role_button.setText("<<")
        assign_role_button.clicked.connect(self.assign_role)
        assign_role_button.setEnabled(False)

        unassign_role_button = QtWidgets.QPushButton(vertical_layout_widget)
        self.unassign_role_button = unassign_role_button
        unassign_role_button.setObjectName("unassign_role_button")
        vertical_layout.addWidget(unassign_role_button)
        unassign_role_button.setText(">>")
        unassign_role_button.clicked.connect(self.unassign_role)
        unassign_role_button.setEnabled(False)

        unassigned_roles_list = QtWidgets.QListWidget(user_info_group)
        self.unassigned_roles_list = unassigned_roles_list
        unassigned_roles_list.setGeometry(QtCore.QRect(550, 310, 351, 192))
        unassigned_roles_list.setObjectName("unassigned_roles_list")
        unassigned_roles_list.currentRowChanged.connect(self.unassigned_roles_selection_changed)

        exclude_from_lookup_label = QtWidgets.QLabel(user_info_group)
        exclude_from_lookup_label.setGeometry(QtCore.QRect(20, 100, 231, 16))
        exclude_from_lookup_label.setObjectName("exclude_from_lookup_label")
        exclude_from_lookup_label.setText("Exclude User from Lookup Results: ")

        key_label = QtWidgets.QLabel(user_info_group)
        key_label.setGeometry(QtCore.QRect(20, 140, 31, 16))
        key_label.setObjectName("key_label")
        key_label.setText("Key: ")

        first_log_in_label = QtWidgets.QLabel(user_info_group)
        first_log_in_label.setGeometry(QtCore.QRect(20, 200, 91, 16))
        first_log_in_label.setObjectName("first_log_in_label")
        first_log_in_label.setText("First Log In: ")

        last_log_in_label = QtWidgets.QLabel(user_info_group)
        last_log_in_label.setGeometry(QtCore.QRect(20, 230, 81, 16))
        last_log_in_label.setObjectName("last_log_in_label")
        last_log_in_label.setText("Last Log In: ")

        first_log_in_value_label = QtWidgets.QLabel(user_info_group)
        self.first_log_in_value_label = first_log_in_value_label
        first_log_in_value_label.setGeometry(QtCore.QRect(110, 200, 60, 16))
        first_log_in_value_label.setObjectName("first_log_in_value_label")
        first_log_in_value_label.setText("Never")

        last_log_in_value_label = QtWidgets.QLabel(user_info_group)
        self.last_log_in_value_label = last_log_in_value_label
        last_log_in_value_label.setGeometry(QtCore.QRect(110, 230, 60, 16))
        last_log_in_value_label.setObjectName("last_log_in_value_label")
        last_log_in_value_label.setText("Never")

        banned_label = QtWidgets.QLabel(user_info_group)
        banned_label.setGeometry(QtCore.QRect(390, 100, 60, 16))
        banned_label.setObjectName("banned_label")
        banned_label.setText("Banned: ")

        exclude_from_lookup_checkbox = QtWidgets.QCheckBox(user_info_group)
        self.exclude_from_lookup_checkbox = exclude_from_lookup_checkbox
        exclude_from_lookup_checkbox.setGeometry(QtCore.QRect(250, 100, 31, 21))
        exclude_from_lookup_checkbox.setText("")
        exclude_from_lookup_checkbox.setObjectName("exclude_from_lookup_checkbox")

        banned_checkbox = QtWidgets.QCheckBox(user_info_group)
        self.banned_checkbox = banned_checkbox
        banned_checkbox.setGeometry(QtCore.QRect(470, 100, 41, 21))
        banned_checkbox.setText("")
        banned_checkbox.setObjectName("banned_checkbox")

        key_text = QtWidgets.QPlainTextEdit(user_info_group)
        self.key_text = key_text
        key_text.setGeometry(QtCore.QRect(70, 140, 831, 41))
        key_text.setObjectName("key_text")

        ip_address_value_label = QtWidgets.QLabel(user_info_group)
        self.ip_address_value_label = ip_address_value_label
        ip_address_value_label.setGeometry(QtCore.QRect(480, 40, 421, 16))
        ip_address_value_label.setObjectName("ip_address_value_label")
        ip_address_value_label.setText("127.0.0.1")

        first_name_text = QtWidgets.QPlainTextEdit(user_info_group)
        self.first_name_text = first_name_text
        first_name_text.setGeometry(QtCore.QRect(110, 60, 251, 31))
        first_name_text.setObjectName("first_name_text")

        last_name_text = QtWidgets.QPlainTextEdit(user_info_group)
        self.last_name_text = last_name_text
        last_name_text.setGeometry(QtCore.QRect(480, 60, 421, 31))
        last_name_text.setObjectName("last_name_text")

        black_listed_label = QtWidgets.QLabel(user_info_group)
        black_listed_label.setGeometry(QtCore.QRect(640, 100, 91, 20))
        black_listed_label.setObjectName("black_listed_label")
        black_listed_label.setText("Black Listed: ")

        black_listed_checkbox = QtWidgets.QCheckBox(user_info_group)
        self.black_listed_checkbox = black_listed_checkbox
        black_listed_checkbox.setGeometry(QtCore.QRect(740, 100, 41, 21))
        black_listed_checkbox.setText("")
        black_listed_checkbox.setObjectName("black_listed_checkbox")

        user_id_value_label = QtWidgets.QLabel(user_info_group)
        self.user_id_value_label = user_id_value_label
        user_id_value_label.setGeometry(QtCore.QRect(110, 40, 81, 16))
        user_id_value_label.setObjectName("user_id_value_label")
        user_id_value_label.setText("Unknown")

        horizontal_layout_widget = QtWidgets.QWidget(self)
        horizontal_layout_widget.setGeometry(QtCore.QRect(580, 60, 361, 41))
        horizontal_layout_widget.setObjectName("horizontalLayoutWidget")

        horizontal_layout = QtWidgets.QHBoxLayout(horizontal_layout_widget)
        horizontal_layout.setContentsMargins(0, 0, 0, 0)
        horizontal_layout.setObjectName("horizontalLayout")

        submit_button = QtWidgets.QPushButton(horizontal_layout_widget)
        self.submit_button = submit_button
        submit_button.setObjectName("submit_button")
        horizontal_layout.addWidget(submit_button)
        submit_button.setText("Submit")
        submit_button.clicked.connect(self.update_user)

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
        delete_user_button.clicked.connect(self.delete_user)

        total_users_label = QtWidgets.QLabel(self)
        total_users_label.setGeometry(QtCore.QRect(10, 690, 101, 16))
        total_users_label.setObjectName("total_users_label")
        total_users_label.setText("Total Users: ")

        total_users_value_label = QtWidgets.QLabel(self)
        self.total_users_value_label = total_users_value_label
        total_users_value_label.setGeometry(QtCore.QRect(130, 690, 121, 16))
        total_users_value_label.setObjectName("total_users_value_label")
        total_users_value_label.setText("Unknown")

        self.roles = self.service.get_roles()
        self.service.roles_changed.connect(self.roles_changed)

        self.users = None
        self.get_users()

    def roles_changed(self, new_roles):
        # remove the deleted role(s) from all users
        if self.roles is not None and len(self.roles) > 0 and len(self.roles) > len(new_roles):
            for key in set(self.roles) - set(new_roles):
                print("removing role key " + key + " from all users")
                for user in self.users:
                    if key in user.AssignedRoleIds:
                        user.AssignedRoleIds.remove(key)
                        self.service.send_update_user(user)

        self.roles = new_roles
        self.user_selection_changed()

    def assigned_roles_selection_changed(self):
        if self.unassign_role_button is not None:
            self.unassign_role_button.setEnabled(self.assigned_roles_list.currentItem() is not None)

    def unassigned_roles_selection_changed(self):
        if self.assign_role_button is not None:
            self.assign_role_button.setEnabled(self.unassigned_roles_list.currentItem() is not None)

    def user_selection_changed(self):
        if self.users is None:
            return

        selected_index = self.user_selection_box.currentIndex()
        selected_user = self.users[selected_index]

        self.user_id_value_label.setText(selected_user.Id)
        self.first_name_text.setPlainText(selected_user.FirstName)
        self.last_name_text.setPlainText(selected_user.LastName)
        self.ip_address_value_label.setText(selected_user.IpAddress)
        self.key_text.setPlainText(selected_user.Key)
        self.first_log_in_value_label.setText(selected_user.FirstLogIn)
        self.last_log_in_value_label.setText(selected_user.LastLogIn)
        self.exclude_from_lookup_checkbox.setChecked(bool(selected_user.ExcludeFromLookup))
        self.black_listed_checkbox.setChecked(bool(selected_user.BlackListed))
        self.banned_checkbox.setChecked(bool(selected_user.Banned))

        if self.roles is not None:
            self.assigned_roles_list.clear()
            for role_id in selected_user.AssignedRoleIds:
                new_item = QListWidgetItem()
                new_item.setText(self.roles[role_id].Id + ": " + self.roles[role_id].Name)
                self.assigned_roles_list.addItem(new_item)

            self.unassigned_roles_list.clear()
            for key, value in self.roles.items():
                if key not in selected_user.AssignedRoleIds:
                    new_item = QListWidgetItem()
                    new_item.setText(self.roles[key].Id + ": " + self.roles[key].Name)
                    self.unassigned_roles_list.addItem(new_item)

    def get_users(self):
        payload = self.service.read_properties_by_group("users")
        users = []
        user_names = []
        print(payload)
        if payload["Properties"] is not None:
            for i in range(len(payload["Properties"])):
                decoded_value = base64.b64decode(payload["Properties"][i]["Value"])
                user_data = json.loads(decoded_value)

                user = UserBuilder() \
                    .with_id(str(payload["Properties"][i]["Id"])) \
                    .with_first_name(user_data["FirstName"]) \
                    .with_last_name(user_data["LastName"]) \
                    .with_ip_address(user_data["IpAddress"]) \
                    .with_key(user_data["Key"]) \
                    .with_first_log_in(user_data["FirstLogIn"]) \
                    .with_last_log_in(user_data["LastLogIn"]) \
                    .exclude_from_lookup(user_data["ExcludeFromLookup"]) \
                    .banned(user_data["Banned"]) \
                    .black_listed(user_data["BlackListed"]) \
                    .with_role_ids(user_data["AssignedRoleIds"]) \
                    .build()

                user_names.append(user.Id + " : " + user.FirstName + " " + user.LastName)
                users.append(user)

            self.users = users
            self.user_selection_box.clear()
            self.user_selection_box.addItems(user_names)
            self.total_users_value_label.setText(str(len(users)))

    def validate_user(self, user, is_new=False):
        errors = []
        if len(user.FirstName) == 0:
            errors.append("First Name is required!")
        if len(user.LastName) == 0:
            errors.append("Last Name is required!")
        if is_new and self.users is not None:
            for existing_user in self.users:
                if existing_user.FirstName == user.FirstName and existing_user.LastName == user.LastName:
                    errors.append("First/last name already exists!")
        return errors

    def add_user(self):
        assigned_roles = []
        for i in range(self.assigned_roles_list.count()):
            pieces = self.assigned_roles_list.item(i).text().split(":")
            assigned_roles.append(pieces[0].strip(" "))

        new_user = UserBuilder() \
            .with_first_name(self.first_name_text.toPlainText()) \
            .with_last_name(self.last_name_text.toPlainText()) \
            .with_key(self.key_text.toPlainText()) \
            .exclude_from_lookup(self.exclude_from_lookup_checkbox.isChecked()) \
            .black_listed(self.black_listed_checkbox.isChecked()) \
            .banned(self.banned_checkbox.isChecked()) \
            .with_role_ids(assigned_roles) \
            .build()

        errors = self.validate_user(new_user, is_new=True)
        message = "\n".join(errors)
        if len(errors) > 0:
            error_dialog = QtWidgets.QErrorMessage(self)
            error_dialog.showMessage(message)
        else:
            self.service.send_add_user(new_user)
            self.get_users()
            self.user_selection_box.setCurrentIndex(self.user_selection_box.count()-1)

    def update_user(self):
        assigned_roles = []
        for i in range(self.assigned_roles_list.count()):
            pieces = self.assigned_roles_list.item(i).text().split(":")
            assigned_roles.append(pieces[0].strip(" "))

        updated_user = UserBuilder() \
            .with_id(self.user_id_value_label.text()) \
            .with_first_name(self.first_name_text.toPlainText()) \
            .with_last_name(self.last_name_text.toPlainText()) \
            .with_ip_address(self.ip_address_value_label.text()) \
            .with_key(self.key_text.toPlainText()) \
            .with_first_log_in(self.first_log_in_value_label.text()) \
            .with_last_log_in(self.last_log_in_value_label.text()) \
            .exclude_from_lookup(self.exclude_from_lookup_checkbox.isChecked()) \
            .banned(self.banned_checkbox.isChecked()) \
            .black_listed(self.black_listed_checkbox.isChecked()) \
            .with_role_ids(assigned_roles) \
            .build()

        errors = self.validate_user(updated_user)
        message = "\n".join(errors)
        if len(errors) > 0:
            error_dialog = QtWidgets.QErrorMessage(self)
            error_dialog.showMessage(message)
        else:
            self.service.send_update_user(updated_user)
            index = self.user_selection_box.currentIndex()
            self.get_users()
            self.user_selection_box.setCurrentIndex(index)

    def delete_user(self):
        self.service.send_delete_user(self.first_name_text.toPlainText() + "." + self.last_name_text.toPlainText())
        self.get_users()

    def assign_role(self):
        item = self.unassigned_roles_list.currentItem()
        if item is not None:
            new_item = QListWidgetItem()
            new_item.setText(item.text())
            self.assigned_roles_list.addItem(new_item)
            self.unassigned_roles_list.takeItem(self.unassigned_roles_list.row(item))

    def unassign_role(self):
        item = self.assigned_roles_list.currentItem()
        if item is not None:
            new_item = QListWidgetItem()
            new_item.setText(item.text())
            self.unassigned_roles_list.addItem(new_item)
            self.assigned_roles_list.takeItem(self.assigned_roles_list.row(item))

