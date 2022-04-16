from PyQt5 import QtWidgets, QtCore


# TODO: finish code
class UserRolesTab(QtWidgets.QWidget):

    def __init__(self, tab_widget, service):
        super().__init__()
        self.service = service

        self.setObjectName("user_roles_tab")
        tab_widget.addTab(self, "User Roles")

        role_selection_box = QtWidgets.QComboBox(self)
        self.role_selection_box = role_selection_box
        role_selection_box.setGeometry(QtCore.QRect(20, 80, 461, 22))
        role_selection_box.setObjectName("role_selection_box")

        horizontal_layout_widget_2 = QtWidgets.QWidget(self)
        horizontal_layout_widget_2.setGeometry(QtCore.QRect(500, 70, 411, 41))
        horizontal_layout_widget_2.setObjectName("horizontalLayoutWidget_2")

        horizontal_layout_2 = QtWidgets.QHBoxLayout(horizontal_layout_widget_2)
        horizontal_layout_2.setContentsMargins(0, 0, 0, 0)
        horizontal_layout_2.setObjectName("horizontalLayout_2")

        submit_role_button = QtWidgets.QPushButton(horizontal_layout_widget_2)
        self.submit_role_button = submit_role_button
        submit_role_button.setObjectName("submit_role_button")
        horizontal_layout_2.addWidget(submit_role_button)
        submit_role_button.setText("Submit")

        clone_role_button = QtWidgets.QPushButton(horizontal_layout_widget_2)
        self.clone_role_button = clone_role_button
        clone_role_button.setObjectName("clone_role_button")
        horizontal_layout_2.addWidget(clone_role_button)
        clone_role_button.setText("Clone Role")

        new_role_button = QtWidgets.QPushButton(horizontal_layout_widget_2)
        self.new_role_button = new_role_button
        new_role_button.setObjectName("new_role_button")
        horizontal_layout_2.addWidget(new_role_button)
        new_role_button.setText("New Role")

        delete_role_button = QtWidgets.QPushButton(horizontal_layout_widget_2)
        self.delete_role_button = delete_role_button
        delete_role_button.setObjectName("delete_role_button")
        horizontal_layout_2.addWidget(delete_role_button)
        delete_role_button.setText("Delete Role")

        role_group_box = QtWidgets.QGroupBox(self)
        role_group_box.setGeometry(QtCore.QRect(20, 150, 921, 811))
        role_group_box.setObjectName("role_group_box")
        role_group_box.setTitle("Role")

        role_name_label = QtWidgets.QLabel(role_group_box)
        role_name_label.setGeometry(QtCore.QRect(40, 50, 60, 16))
        role_name_label.setObjectName("role_name_label")
        role_name_label.setText("Name: ")

        role_enabled_label = QtWidgets.QLabel(role_group_box)
        role_enabled_label.setGeometry(QtCore.QRect(40, 80, 60, 16))
        role_enabled_label.setObjectName("role_enabled_label")
        role_enabled_label.setText("Enabled: ")

        role_access_modifiers_label = QtWidgets.QLabel(role_group_box)
        role_access_modifiers_label.setGeometry(QtCore.QRect(40, 170, 121, 16))
        role_access_modifiers_label.setObjectName("role_access_modifiers_label")
        role_access_modifiers_label.setText("Access Modifiers: ")

        date_created_label = QtWidgets.QLabel(role_group_box)
        date_created_label.setGeometry(QtCore.QRect(40, 110, 91, 16))
        date_created_label.setObjectName("date_created_label")
        date_created_label.setText("Date Created:")

        role_enabled_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.role_enabled_checkbox = role_enabled_checkbox
        role_enabled_checkbox.setGeometry(QtCore.QRect(180, 80, 31, 21))
        role_enabled_checkbox.setText("")
        role_enabled_checkbox.setObjectName("role_enabled_checkbox")

        role_name_text = QtWidgets.QPlainTextEdit(role_group_box)
        self.role_name_text = role_name_text
        role_name_text.setGeometry(QtCore.QRect(180, 40, 441, 31))
        role_name_text.setObjectName("role_name_text")

        date_created_value_label = QtWidgets.QLabel(role_group_box)
        self.date_created_value_label = date_created_value_label
        date_created_value_label.setGeometry(QtCore.QRect(180, 110, 231, 16))
        date_created_value_label.setObjectName("date_created_value_label")
        date_created_value_label.setText("Never")

        access_all_plugins_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.access_all_plugins_checkbox = access_all_plugins_checkbox
        access_all_plugins_checkbox.setGeometry(QtCore.QRect(700, 200, 171, 21))
        access_all_plugins_checkbox.setObjectName("access_all_plugins_checkbox")
        access_all_plugins_checkbox.setText("Access All Plug-Ins")

        subscribe_feeds_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.subscribe_feeds_checkbox = subscribe_feeds_checkbox
        subscribe_feeds_checkbox.setGeometry(QtCore.QRect(520, 220, 171, 21))
        subscribe_feeds_checkbox.setObjectName("subscribe_feeds_checkbox")
        subscribe_feeds_checkbox.setText("Feeds Subscribe")

        limit_daily_connections_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.limit_daily_connections_checkbox = limit_daily_connections_checkbox
        limit_daily_connections_checkbox.setGeometry(QtCore.QRect(40, 390, 171, 21))
        limit_daily_connections_checkbox.setObjectName("limit_daily_connections_checkbox")
        limit_daily_connections_checkbox.setText("Limit Daily Connections")

        edit_user_roles_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.edit_user_roles_checkbox = edit_user_roles_checkbox
        edit_user_roles_checkbox.setGeometry(QtCore.QRect(220, 300, 191, 21))
        edit_user_roles_checkbox.setObjectName("edit_user_roles_checkbox")
        edit_user_roles_checkbox.setText("Edit User Roles")

        edit_users_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.edit_users_checkbox = edit_users_checkbox
        edit_users_checkbox.setGeometry(QtCore.QRect(220, 260, 191, 21))
        edit_users_checkbox.setObjectName("edit_users_checkbox")
        edit_users_checkbox.setText("Edit Users")

        limit_connection_time_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.limit_connection_time_checkbox = limit_connection_time_checkbox
        limit_connection_time_checkbox.setGeometry(QtCore.QRect(40, 350, 171, 21))
        limit_connection_time_checkbox.setObjectName("limit_connection_time_checkbox")
        limit_connection_time_checkbox.setText("Limit Connection Time")

        connect_remotely_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.connect_remotely_checkbox = connect_remotely_checkbox
        connect_remotely_checkbox.setGeometry(QtCore.QRect(700, 220, 141, 21))
        connect_remotely_checkbox.setObjectName("connect_remotely_checkbox")
        connect_remotely_checkbox.setText("Connect Remotely")

        edit_properties_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.edit_properties_checkbox = edit_properties_checkbox
        edit_properties_checkbox.setGeometry(QtCore.QRect(220, 220, 191, 21))
        edit_properties_checkbox.setObjectName("edit_properties_checkbox")
        edit_properties_checkbox.setText("Edit Properties")

        user_lookup_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.user_lookup_checkbox = user_lookup_checkbox
        user_lookup_checkbox.setGeometry(QtCore.QRect(520, 280, 141, 21))
        user_lookup_checkbox.setObjectName("user_lookup_checkbox")
        user_lookup_checkbox.setText("User Lookup")

        post_messages_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.post_messages_checkbox = post_messages_checkbox
        post_messages_checkbox.setGeometry(QtCore.QRect(520, 260, 151, 21))
        post_messages_checkbox.setObjectName("post_messages_checkbox")
        post_messages_checkbox.setText("Post Messages")

        super_admin_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.super_admin_checkbox = super_admin_checkbox
        super_admin_checkbox.setGeometry(QtCore.QRect(40, 200, 151, 21))
        super_admin_checkbox.setObjectName("super_admin_checkbox")
        super_admin_checkbox.setText("Is Super Admin")

        edit_system_properties_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.edit_system_properties_checkbox = edit_system_properties_checkbox
        edit_system_properties_checkbox.setGeometry(QtCore.QRect(40, 240, 161, 21))
        edit_system_properties_checkbox.setObjectName("edit_system_properties_checkbox")
        edit_system_properties_checkbox.setText("Edit System Properties")

        edit_plugins_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.edit_plugins_checkbox = edit_plugins_checkbox
        edit_plugins_checkbox.setGeometry(QtCore.QRect(40, 280, 161, 21))
        edit_plugins_checkbox.setObjectName("edit_plugins_checkbox")
        edit_plugins_checkbox.setText("Edit Plug-Ins")

        max_daily_connections_label = QtWidgets.QLabel(role_group_box)
        max_daily_connections_label.setGeometry(QtCore.QRect(240, 390, 151, 16))
        max_daily_connections_label.setObjectName("max_daily_connections_label")
        max_daily_connections_label.setText("Max Daily Connections: ")

        time_per_connection_label = QtWidgets.QLabel(role_group_box)
        time_per_connection_label.setGeometry(QtCore.QRect(240, 350, 181, 16))
        time_per_connection_label.setObjectName("time_per_connection_label")
        time_per_connection_label.setText("Time Limit Per Connection: ")

        minutes_per_connection_text = QtWidgets.QPlainTextEdit(role_group_box)
        self.minutes_per_connection_text = minutes_per_connection_text
        minutes_per_connection_text.setGeometry(QtCore.QRect(430, 340, 101, 31))
        minutes_per_connection_text.setObjectName("minutes_per_connection_text")

        daily_connections_text = QtWidgets.QPlainTextEdit(role_group_box)
        self.daily_connections_text = daily_connections_text
        daily_connections_text.setGeometry(QtCore.QRect(430, 380, 101, 31))
        daily_connections_text.setObjectName("daily_connections_text")

        accessible_plugins_list = QtWidgets.QListWidget(role_group_box)
        self.accessible_plugins_list = accessible_plugins_list
        accessible_plugins_list.setGeometry(QtCore.QRect(40, 460, 341, 321))
        accessible_plugins_list.setObjectName("accessible_plugins_list")

        unaccessible_plugins_list = QtWidgets.QListWidget(role_group_box)
        self.unaccessible_plugins_list = unaccessible_plugins_list
        unaccessible_plugins_list.setGeometry(QtCore.QRect(540, 460, 341, 321))
        unaccessible_plugins_list.setObjectName("unaccessible_plugins_list")

        access_plugin_add_button = QtWidgets.QPushButton(role_group_box)
        self.access_plugin_add_button = access_plugin_add_button
        access_plugin_add_button.setGeometry(QtCore.QRect(400, 560, 119, 26))
        access_plugin_add_button.setObjectName("access_plugin_add_button")
        access_plugin_add_button.setText("<<")

        access_plugin_remove_button = QtWidgets.QPushButton(role_group_box)
        self.access_plugin_remove_button = access_plugin_remove_button
        access_plugin_remove_button.setGeometry(QtCore.QRect(400, 590, 119, 26))
        access_plugin_remove_button.setObjectName("access_plugin_remove_button")
        access_plugin_remove_button.setText(">>")

        minutes_label = QtWidgets.QLabel(role_group_box)
        minutes_label.setGeometry(QtCore.QRect(540, 350, 60, 16))
        minutes_label.setObjectName("minutes_label")
        minutes_label.setText("minutes")

        line = QtWidgets.QFrame(role_group_box)
        line.setGeometry(QtCore.QRect(420, 200, 20, 121))
        line.setFrameShape(QtWidgets.QFrame.VLine)
        line.setFrameShadow(QtWidgets.QFrame.Sunken)
        line.setObjectName("line")

        accessible_plugins_label = QtWidgets.QLabel(role_group_box)
        accessible_plugins_label.setGeometry(QtCore.QRect(40, 430, 141, 16))
        accessible_plugins_label.setObjectName("accessible_plugins_label")
        accessible_plugins_label.setText("Accessible Plug-Ins: ")

        view_system_properties_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.view_system_properties_checkbox = view_system_properties_checkbox
        view_system_properties_checkbox.setGeometry(QtCore.QRect(40, 220, 171, 21))
        view_system_properties_checkbox.setObjectName("view_system_properties_checkbox")
        view_system_properties_checkbox.setText("View System Properties")

        view_properties_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.view_properties_checkbox = view_properties_checkbox
        view_properties_checkbox.setGeometry(QtCore.QRect(220, 200, 141, 21))
        view_properties_checkbox.setObjectName("view_properties_checkbox")
        view_properties_checkbox.setText("View Properties")

        view_plugins_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.view_plugins_checkbox = view_plugins_checkbox
        view_plugins_checkbox.setGeometry(QtCore.QRect(40, 260, 141, 21))
        view_plugins_checkbox.setObjectName("view_plugins_checkbox")
        view_plugins_checkbox.setText("View Plug-Ins")

        view_messages_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.view_messages_checkbox = view_messages_checkbox
        view_messages_checkbox.setGeometry(QtCore.QRect(520, 240, 141, 21))
        view_messages_checkbox.setObjectName("view_messages_checkbox")
        view_messages_checkbox.setText("View Messages")

        view_feeds_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.view_feeds_checkbox = view_feeds_checkbox
        view_feeds_checkbox.setGeometry(QtCore.QRect(520, 200, 141, 21))
        view_feeds_checkbox.setObjectName("view_feeds_checkbox")
        view_feeds_checkbox.setText("View Feeds")

        view_user_roles_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.view_user_roles_checkbox = view_user_roles_checkbox
        view_user_roles_checkbox.setGeometry(QtCore.QRect(220, 280, 141, 21))
        view_user_roles_checkbox.setObjectName("view_user_roles_checkbox")
        view_user_roles_checkbox.setText("View User Roles")

        view_users_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.view_users_checkbox = view_users_checkbox
        view_users_checkbox.setGeometry(QtCore.QRect(220, 240, 141, 21))
        view_users_checkbox.setObjectName("view_users_checkbox")
        view_users_checkbox.setText("View Users")
