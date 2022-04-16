from PyQt5 import QtWidgets, QtCore


# TODO: finish code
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

        unassign_role_button = QtWidgets.QPushButton(vertical_layout_widget)
        self.unassign_role_button = unassign_role_button
        unassign_role_button.setObjectName("unassign_role_button")
        vertical_layout.addWidget(unassign_role_button)
        unassign_role_button.setText(">>")

        unassigned_roles_list = QtWidgets.QListWidget(user_info_group)
        self.unassigned_roles_list = unassigned_roles_list
        unassigned_roles_list.setGeometry(QtCore.QRect(550, 310, 351, 192))
        unassigned_roles_list.setObjectName("unassigned_roles_list")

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

        new_user_button = QtWidgets.QPushButton(horizontal_layout_widget)
        self.new_user_button = new_user_button
        new_user_button.setObjectName("new_user_button")
        horizontal_layout.addWidget(new_user_button)
        new_user_button.setText("New User")

        delete_user_button = QtWidgets.QPushButton(horizontal_layout_widget)
        self.delete_user_button = delete_user_button
        delete_user_button.setObjectName("delete_user_button")
        horizontal_layout.addWidget(delete_user_button)
        delete_user_button.setText("Delete User")

        total_users_label = QtWidgets.QLabel(self)
        total_users_label.setGeometry(QtCore.QRect(10, 690, 101, 16))
        total_users_label.setObjectName("total_users_label")
        total_users_label.setText("Total Users: ")

        total_users_value_label = QtWidgets.QLabel(self)
        self.total_users_value_label = total_users_value_label
        total_users_value_label.setGeometry(QtCore.QRect(130, 690, 121, 16))
        total_users_value_label.setObjectName("total_users_value_label")
        total_users_value_label.setText("Unknown")
