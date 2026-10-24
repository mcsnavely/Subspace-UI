import datetime

from PyQt5 import QtGui, QtWidgets
from PyQt5.QtCore import Qt, pyqtSlot

from PyQt5.QtWidgets import QListWidgetItem

from controller.data_transfer_objects.user_model import UserBuilder
from view.custom_ui_components.custom_ui_controls.list_item_mover_button import ListItemMoverButton


class UsersTab(QtWidgets.QWidget):

    def __init__(self, tab_widget, admin_controller):
        super().__init__()
        self.__controller = admin_controller
        self.roles = None
        self.users = None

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

        vertical_layout_widget = QtWidgets.QWidget(user_info_group)
        vertical_layout_widget.setObjectName("verticalLayoutWidget")

        vertical_layout = QtWidgets.QVBoxLayout(vertical_layout_widget)
        vertical_layout.setContentsMargins(0, 0, 0, 0)
        vertical_layout.setObjectName("verticalLayout")

        unassigned_roles_list = QtWidgets.QListWidget(user_info_group)
        self.unassigned_roles_list = unassigned_roles_list
        unassigned_roles_list.setObjectName("unassigned_roles_list")

        assign_role_button = ListItemMoverButton(vertical_layout_widget, self.unassigned_roles_list, self.assigned_roles_list)
        self.assign_role_button = assign_role_button
        assign_role_button.setObjectName("assign_role_button")
        vertical_layout.addWidget(assign_role_button)
        assign_role_button.setText("<<")

        unassign_role_button = ListItemMoverButton(vertical_layout_widget, self.assigned_roles_list, self.unassigned_roles_list)
        self.unassign_role_button = unassign_role_button
        unassign_role_button.setObjectName("unassign_role_button")
        vertical_layout.addWidget(unassign_role_button)
        unassign_role_button.setText(">>")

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
        total_users_label.setObjectName("total_users_label")
        total_users_label.setText("Total Users: ")

        total_users_value_label = QtWidgets.QLabel(self)
        self.total_users_value_label = total_users_value_label
        total_users_value_label.setObjectName("total_users_value_label")
        total_users_value_label.setText("0")

        layout = QtWidgets.QVBoxLayout(self)
        layout.addWidget(user_selection_box)
        layout.addWidget(horizontal_layout_widget)
        horizontal_layout.addStretch()
        scroll = QtWidgets.QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        scroll.setWidget(user_info_group)
        layout.addWidget(scroll, 1)
        group_layout = QtWidgets.QVBoxLayout(user_info_group)
        group_layout.setContentsMargins(8, 8, 8, 8)
        group_layout.setSpacing(6)
        group_layout.setAlignment(Qt.AlignTop)
        form = QtWidgets.QFormLayout()
        form.setVerticalSpacing(4)
        form.setFieldGrowthPolicy(QtWidgets.QFormLayout.AllNonFixedFieldsGrow)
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
            checkbox.setSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        group_layout.addLayout(form)
        first_name_text.setFixedHeight(36)
        last_name_text.setFixedHeight(36)
        password_hash_label.setWordWrapMode(QtGui.QTextOption.WrapAnywhere)
        password_hash_label.setFixedHeight(password_hash_label.fontMetrics().lineSpacing() * 2 + 10)
        password_hash_label.setMinimumWidth(0)
        password_hash_label.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        ip_address_value_label.setWordWrap(True)
        role_lists = QtWidgets.QGridLayout()
        role_lists.setContentsMargins(0, 0, 0, 0)
        role_lists.setHorizontalSpacing(6)
        role_lists.setVerticalSpacing(3)
        role_lists.setColumnStretch(0, 1)
        role_lists.setColumnStretch(2, 1)
        role_lists.addWidget(assigned_roles_label, 0, 0)
        role_lists.addWidget(QtWidgets.QLabel("Available Roles:", user_info_group), 0, 2)
        role_lists.addWidget(assigned_roles_list, 1, 0)
        role_lists.addWidget(vertical_layout_widget, 1, 1)
        role_lists.addWidget(unassigned_roles_list, 1, 2)
        for role_list in (assigned_roles_list, unassigned_roles_list):
            role_list.setMinimumWidth(80)
            role_list.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Fixed)
            role_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
            role_list.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
            role_list.model().rowsInserted.connect(self.resize_role_lists)
            role_list.model().rowsRemoved.connect(self.resize_role_lists)
            role_list.model().modelReset.connect(self.resize_role_lists)
        for button in (assign_role_button, unassign_role_button):
            button.setFixedWidth(button.sizeHint().height() + 8)
        assign_role_button.setToolTip("Assign selected role")
        unassign_role_button.setToolTip("Remove selected role")
        vertical_layout.setAlignment(Qt.AlignCenter)
        group_layout.addLayout(role_lists)
        self.resize_role_lists()
        totals = QtWidgets.QHBoxLayout()
        totals.addWidget(total_users_label)
        totals.addWidget(total_users_value_label)
        totals.addStretch()
        layout.addLayout(totals)

        self.__controller.roles_model.roles_model_changed.connect(self.roles_change)
        self.__controller.get_roles()

        self.__controller.users_model.user_model_changed.connect(self.users_change)
        self.get_users()

    def resize_role_lists(self, *_):
        lists = (self.assigned_roles_list, self.unassigned_roles_list)
        rows = max(2, min(4, max(role_list.count() for role_list in lists)))
        row_height = max(role_list.fontMetrics().height() + 4 for role_list in lists)
        for role_list in lists:
            role_list.setFixedHeight(rows * row_height + 2 * role_list.frameWidth()
                                     + role_list.horizontalScrollBar().sizeHint().height())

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
        if self.users is None:
            self.clear_user_ui()
            return

        selected_index = self.user_selection_box.currentIndex()
        selected_user = self.users[selected_index]

        self.user_id_value_label.setText(selected_user.id)
        self.first_name_text.setPlainText(selected_user.firstName)
        self.last_name_text.setPlainText(selected_user.lastName)
        self.ip_address_value_label.setText(selected_user.ipAddress)
        self.password_hash_label.setPlainText(selected_user.passwordHash)

        try:
            self.first_log_in_value_label.clear()
            self.last_log_in_value_label.clear()
            if selected_user.firstLogIn is not None and len(selected_user.firstLogIn) > 0:
                self.first_log_in_value_label.setText("{}".format(datetime.datetime.fromtimestamp(int(selected_user.firstLogIn))))
            if selected_user.lastLogIn is not None and len(selected_user.lastLogIn) > 0:
                self.last_log_in_value_label.setText("{}".format(datetime.datetime.fromtimestamp(int(selected_user.lastLogIn))))
        except Exception as e:
            print(e)

        self.exclude_from_lookup_checkbox.setChecked(bool(selected_user.excludeFromLookup))
        self.black_listed_checkbox.setChecked(bool(selected_user.blackListed))
        self.banned_checkbox.setChecked(bool(selected_user.banned))

        if self.roles is not None:
            self.assigned_roles_list.clear()
            for role_id in selected_user.assignedRoleIds:
                new_item = QListWidgetItem()
                if role_id in self.roles:
                    new_item.setText(self.roles[role_id].id + ": " + self.roles[role_id].name)
                self.assigned_roles_list.addItem(new_item)

            self.unassigned_roles_list.clear()
            for key, value in self.roles.items():
                if key not in selected_user.assignedRoleIds:
                    new_item = QListWidgetItem()
                    new_item.setText(self.roles[key].id + ": " + self.roles[key].name)
                    self.unassigned_roles_list.addItem(new_item)

    def get_users(self):
        self.__controller.get_users()

    @pyqtSlot()
    def users_change(self):
        users = self.__controller.users_model.contents
        user_names = []
        if users is not None:
            for user in users:
                user_names.append(user.id + " : " + user.firstName + " " + user.lastName)

            self.users = users
            self.user_selection_box.clear()
            self.user_selection_box.addItems(user_names)
            self.total_users_value_label.setText(str(len(users)))

        else:
            self.users = None
            self.clear_user_ui()

    def clear_user_ui(self):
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

        if self.roles is not None:
            self.unassigned_roles_list.clear()
            for key, value in self.roles.items():
                new_item = QListWidgetItem()
                new_item.setText(self.roles[key].id + ": " + self.roles[key].name)
                self.unassigned_roles_list.addItem(new_item)

    def validate_user(self, user, is_new=False):
        errors = []
        if len(user.firstName) == 0:
            errors.append("First Name is required!")
        if len(user.lastName) == 0:
            errors.append("Last Name is required!")
        if is_new and self.users is not None:
            for existing_user in self.users:
                if existing_user.firstName == user.firstName and existing_user.lastName == user.lastName:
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
            self.__controller.add_user(new_user)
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
            .with_first_log_in(self.first_log_in_value_label.text()) \
            .with_last_log_in(self.last_log_in_value_label.text()) \
            .exclude_from_lookup(self.exclude_from_lookup_checkbox.isChecked()) \
            .with_password(self.password_hash_label.toPlainText()) \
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
            self.__controller.update_user(updated_user)
            index = self.user_selection_box.currentIndex()
            self.get_users()
            self.user_selection_box.setCurrentIndex(index)

    def delete_user(self):
        self.__controller.delete_user(self.user_id_value_label.text())
