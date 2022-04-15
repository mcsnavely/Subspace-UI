# -*- coding: utf-8 -*-

import base64
import json

from PyQt5 import QtCore, QtWidgets
from PyQt5.QtWidgets import QWidget, QTableWidgetItem

from custom_ui_components.drag_and_drop_viewer import DragAndDropViewer
from data_transfer_objects.system_properties import SystemProperties

# TODO: finish code for users tab
# TODO: finish code for user roles tab

from services.properties import PropertiesService, extract_system_property_model


def populate_id_in_table_row(table_widget, payload, row):
    table_widget.setItem(row, 0, QTableWidgetItem(str(payload["Properties"][row]["Id"])))
    table_widget.item(row, 0).setFlags(QtCore.Qt.ItemIsEnabled)
    table_widget.setItem(row, 1, QTableWidgetItem(payload["Properties"][row]["Name"]))


class Ui_AdminWindow(QWidget):
    s = None
    is_accepting_user_input = False
    service = None

    def __init__(self):
        super().__init__()
        self.system_properties = SystemProperties()

        self.setObjectName("AdminWindow")
        self.setWindowTitle("Admin")
        self.resize(989, 1124)

        self.centralwidget = QtWidgets.QWidget(self)
        self.centralwidget.setObjectName("centralwidget")

        self.tabWidget = QtWidgets.QTabWidget(self.centralwidget)
        self.tabWidget.setGeometry(QtCore.QRect(10, 20, 971, 1071))
        self.tabWidget.setLayoutDirection(QtCore.Qt.LeftToRight)
        self.tabWidget.setTabPosition(QtWidgets.QTabWidget.North)
        self.tabWidget.setTabShape(QtWidgets.QTabWidget.Rounded)
        self.tabWidget.setObjectName("tab_widget")

        self.init_system_tab(self.tabWidget)
        self.init_plugins_tab(self.tabWidget)
        self.init_properties_tab(self.tabWidget)
        self.init_users_tab(self.tabWidget)
        self.init_user_roles_tab(self.tabWidget)

        self.tabWidget.setCurrentIndex(2)
        QtCore.QMetaObject.connectSlotsByName(self)

    def init_system_tab(self, tab_widget):
        system_tab = QtWidgets.QWidget()
        system_tab.setObjectName("system_tab")
        system_tab.setAcceptDrops(True)

        system_tab = QtWidgets.QWidget()
        system_tab.setObjectName("system_tab")

        system_info_submit_button = QtWidgets.QPushButton(system_tab)
        system_info_submit_button.setGeometry(QtCore.QRect(10, 800, 81, 26))
        system_info_submit_button.setObjectName("system_info_submit_button")
        system_info_submit_button.setText("Submit")
        system_info_submit_button.clicked.connect(self.update_system_properties)

        groupBox = QtWidgets.QGroupBox(system_tab)
        groupBox.setGeometry(QtCore.QRect(20, 30, 923, 749))
        groupBox.setObjectName("groupBox")
        groupBox.setTitle("System Properties")

        system_name_label = QtWidgets.QLabel(groupBox)
        system_name_label.setGeometry(QtCore.QRect(30, 50, 92, 28))
        system_name_label.setObjectName("system_name_label")
        system_name_label.setText("System Name: ")

        system_name_edit = QtWidgets.QPlainTextEdit(groupBox)
        system_name_edit.setGeometry(QtCore.QRect(130, 50, 751, 31))
        system_name_edit.setObjectName("system_name_edit")

        system_description_label = QtWidgets.QLabel(groupBox)
        system_description_label.setGeometry(QtCore.QRect(30, 90, 81, 16))
        system_description_label.setObjectName("system_description_label")
        system_description_label.setText("Description: ")

        system_description_edit = QtWidgets.QPlainTextEdit(groupBox)
        system_description_edit.setGeometry(QtCore.QRect(130, 90, 751, 131))
        system_description_edit.setObjectName("system_description_edit")

        system_info_label = QtWidgets.QLabel(groupBox)
        system_info_label.setGeometry(QtCore.QRect(30, 230, 81, 16))
        system_info_label.setObjectName("system_info_label")
        system_info_label.setText("System Info: ")

        system_info_edit = QtWidgets.QPlainTextEdit(groupBox)
        system_info_edit.setGeometry(QtCore.QRect(130, 230, 751, 51))
        system_info_edit.setObjectName("system_info_edit")

        version_label = QtWidgets.QLabel(groupBox)
        version_label.setGeometry(QtCore.QRect(30, 300, 131, 16))
        version_label.setObjectName("version_label")
        version_label.setText("Subspace Version: ")

        version_text = QtWidgets.QLabel(groupBox)
        version_text.setGeometry(QtCore.QRect(160, 300, 711, 16))
        version_text.setObjectName("version_text")
        version_text.setText("No version info found")

        system_banner_label = QtWidgets.QLabel(groupBox)
        system_banner_label.setGeometry(QtCore.QRect(30, 330, 111, 16))
        system_banner_label.setObjectName("system_banner_label")
        system_banner_label.setText("System Banner: ")

        system_banner_view = DragAndDropViewer(groupBox)
        system_banner_view.setGeometry(QtCore.QRect(30, 360, 861, 151))
        system_banner_view.setObjectName("system_banner_view")
        system_banner_view.setAcceptDrops(True)

        owner_name_label = QtWidgets.QLabel(groupBox)
        owner_name_label.setGeometry(QtCore.QRect(30, 530, 91, 16))
        owner_name_label.setObjectName("owner_name_label")
        owner_name_label.setText("Owner Name: ")

        owner_avatar_label = QtWidgets.QLabel(groupBox)
        owner_avatar_label.setGeometry(QtCore.QRect(30, 600, 91, 16))
        owner_avatar_label.setObjectName("owner_avatar_label")
        owner_avatar_label.setText("Owner Avatar: ")

        owner_avatar_view = DragAndDropViewer(groupBox)
        owner_avatar_view.setGeometry(QtCore.QRect(130, 600, 171, 121))
        owner_avatar_view.setObjectName("owner_avatar_view")
        owner_avatar_view.setAcceptDrops(True)

        owner_name_edit = QtWidgets.QPlainTextEdit(groupBox)
        owner_name_edit.setGeometry(QtCore.QRect(130, 530, 321, 41))
        owner_name_edit.setObjectName("owner_name_edit")

        tab_widget.addTab(system_tab, "System")

    def init_plugins_tab(self, tab_widget):
        plugins_tab = QtWidgets.QWidget(tab_widget)
        plugins_tab.setObjectName("plugins_tab")

        plugins_table_widget = QtWidgets.QTableWidget(plugins_tab)
        plugins_table_widget.setSortingEnabled(True)
        plugins_table_widget.itemChanged.connect(self.plugin_cell_modified)
        plugins_table_widget.itemSelectionChanged.connect(self.plugin_item_selection_change)

        plugins_table_widget.setGeometry(QtCore.QRect(15, 31, 921, 651))
        plugins_table_widget.setObjectName("plugins_table_widget")
        plugins_table_widget.setColumnCount(5)
        plugins_table_widget.setHorizontalHeaderLabels(["Id", "Name", "Version", "Key", "Description"])
        plugins_table_widget.setRowCount(0)

        plugin_add_button = QtWidgets.QPushButton(plugins_tab)
        plugin_add_button.setGeometry(QtCore.QRect(10, 700, 81, 26))
        plugin_add_button.setObjectName("plugin_add_button")
        plugin_add_button.setText("Add")
        plugin_add_button.clicked.connect(self.add_plugin)

        plugin_delete_button = QtWidgets.QPushButton(plugins_tab)
        plugin_delete_button.setGeometry(QtCore.QRect(97, 700, 81, 26))
        plugin_delete_button.setObjectName("plugin_delete_button")
        plugin_delete_button.setText("Delete")
        plugin_delete_button.setEnabled(False)
        plugin_delete_button.clicked.connect(self.delete_plugin)

        tab_widget.addTab(plugins_tab, "Plug-ins")

    def init_properties_tab(self, tab_widget):
        properties_tab = QtWidgets.QWidget(tab_widget)
        properties_tab.setObjectName("properties_tab")

        table_widget = QtWidgets.QTableWidget(properties_tab)
        table_widget.setGeometry(QtCore.QRect(10, 30, 941, 911))
        table_widget.setSizeAdjustPolicy(QtWidgets.QAbstractScrollArea.AdjustToContents)
        table_widget.setProperty("showDropIndicator", False)
        table_widget.setDragDropOverwriteMode(False)
        table_widget.setColumnCount(3)
        table_widget.setHorizontalHeaderLabels(["Id", "Name", "Value"])
        table_widget.setObjectName("tableWidget")
        table_widget.setRowCount(0)
        table_widget.itemChanged.connect(self.property_cell_modified)
        table_widget.itemSelectionChanged.connect(self.property_item_selection_change)
        table_widget.setWordWrap(True)
        table_widget.setSortingEnabled(True)

        horizontal_layout_widget = QtWidgets.QWidget(properties_tab)
        horizontal_layout_widget.setGeometry(QtCore.QRect(10, 960, 321, 61))
        horizontal_layout_widget.setObjectName("horizontalLayoutWidget")

        horizontal_layout = QtWidgets.QHBoxLayout(horizontal_layout_widget)
        horizontal_layout.setContentsMargins(0, 0, 0, 0)
        horizontal_layout.setObjectName("horizontalLayout")

        add_button = QtWidgets.QPushButton(horizontal_layout_widget)
        add_button.setObjectName("add_button")
        add_button.setText("Add")
        add_button.clicked.connect(self.add_property)
        horizontal_layout.addWidget(add_button)

        delete_button = QtWidgets.QPushButton(horizontal_layout_widget)
        delete_button.setObjectName("delete_button")
        delete_button.setText("Delete")
        delete_button.clicked.connect(self.delete_property)
        delete_button.setEnabled(False)
        horizontal_layout.addWidget(delete_button)

        tab_widget.addTab(properties_tab, "Properties")

    def init_users_tab(self, tab_widget):
        users_tab = QtWidgets.QWidget()
        users_tab.setObjectName("users_tab")
        tab_widget.addTab(users_tab, "Users")

        user_selection_box = QtWidgets.QComboBox(users_tab)
        user_selection_box.setGeometry(QtCore.QRect(10, 70, 501, 22))
        user_selection_box.setObjectName("user_selection_box")

        user_info_group = QtWidgets.QGroupBox(users_tab)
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
        assigned_roles_list.setGeometry(QtCore.QRect(30, 310, 341, 192))
        assigned_roles_list.setObjectName("assigned_roles_list")

        vertical_layout_widget = QtWidgets.QWidget(user_info_group)
        vertical_layout_widget.setGeometry(QtCore.QRect(400, 310, 121, 71))
        vertical_layout_widget.setObjectName("verticalLayoutWidget")

        vertical_layout = QtWidgets.QVBoxLayout(vertical_layout_widget)
        vertical_layout.setContentsMargins(0, 0, 0, 0)
        vertical_layout.setObjectName("verticalLayout")

        assign_role_button = QtWidgets.QPushButton(vertical_layout_widget)
        assign_role_button.setObjectName("assign_role_button")
        vertical_layout.addWidget(assign_role_button)
        assign_role_button.setText("<<")

        unassign_role_button = QtWidgets.QPushButton(vertical_layout_widget)
        unassign_role_button.setObjectName("unassign_role_button")
        vertical_layout.addWidget(unassign_role_button)
        unassign_role_button.setText(">>")

        unassigned_roles_list = QtWidgets.QListWidget(user_info_group)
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
        first_log_in_value_label.setGeometry(QtCore.QRect(110, 200, 60, 16))
        first_log_in_value_label.setObjectName("first_log_in_value_label")
        first_log_in_value_label.setText("Never")

        last_log_in_value_label = QtWidgets.QLabel(user_info_group)
        last_log_in_value_label.setGeometry(QtCore.QRect(110, 230, 60, 16))
        last_log_in_value_label.setObjectName("last_log_in_value_label")
        last_log_in_value_label.setText("Never")

        banned_label = QtWidgets.QLabel(user_info_group)
        banned_label.setGeometry(QtCore.QRect(390, 100, 60, 16))
        banned_label.setObjectName("banned_label")
        banned_label.setText("Banned: ")

        exclude_from_lookup_checkbox = QtWidgets.QCheckBox(user_info_group)
        exclude_from_lookup_checkbox.setGeometry(QtCore.QRect(250, 100, 31, 21))
        exclude_from_lookup_checkbox.setText("")
        exclude_from_lookup_checkbox.setObjectName("exclude_from_lookup_checkbox")

        banned_checkbox = QtWidgets.QCheckBox(user_info_group)
        banned_checkbox.setGeometry(QtCore.QRect(470, 100, 41, 21))
        banned_checkbox.setText("")
        banned_checkbox.setObjectName("banned_checkbox")

        key_text = QtWidgets.QPlainTextEdit(user_info_group)
        key_text.setGeometry(QtCore.QRect(70, 140, 831, 41))
        key_text.setObjectName("key_text")

        ip_address_value_label = QtWidgets.QLabel(user_info_group)
        ip_address_value_label.setGeometry(QtCore.QRect(480, 40, 421, 16))
        ip_address_value_label.setObjectName("ip_address_value_label")
        ip_address_value_label.setText("127.0.0.1")

        first_name_text = QtWidgets.QPlainTextEdit(user_info_group)
        first_name_text.setGeometry(QtCore.QRect(110, 60, 251, 31))
        first_name_text.setObjectName("first_name_text")

        last_name_text = QtWidgets.QPlainTextEdit(user_info_group)
        last_name_text.setGeometry(QtCore.QRect(480, 60, 421, 31))
        last_name_text.setObjectName("last_name_text")

        black_listed_label = QtWidgets.QLabel(user_info_group)
        black_listed_label.setGeometry(QtCore.QRect(640, 100, 91, 20))
        black_listed_label.setObjectName("black_listed_label")
        black_listed_label.setText("Black Listed: ")

        black_listed_checkbox = QtWidgets.QCheckBox(user_info_group)
        black_listed_checkbox.setGeometry(QtCore.QRect(740, 100, 41, 21))
        black_listed_checkbox.setText("")
        black_listed_checkbox.setObjectName("black_listed_checkbox")

        user_id_value_label = QtWidgets.QLabel(user_info_group)
        user_id_value_label.setGeometry(QtCore.QRect(110, 40, 81, 16))
        user_id_value_label.setObjectName("user_id_value_label")
        user_id_value_label.setText("Unknown")

        horizontal_layout_widget = QtWidgets.QWidget(users_tab)
        horizontal_layout_widget.setGeometry(QtCore.QRect(580, 60, 361, 41))
        horizontal_layout_widget.setObjectName("horizontalLayoutWidget")

        horizontal_layout = QtWidgets.QHBoxLayout(horizontal_layout_widget)
        horizontal_layout.setContentsMargins(0, 0, 0, 0)
        horizontal_layout.setObjectName("horizontalLayout")

        submit_button = QtWidgets.QPushButton(horizontal_layout_widget)
        submit_button.setObjectName("submit_button")
        horizontal_layout.addWidget(submit_button)
        submit_button.setText("Submit")

        new_user_button = QtWidgets.QPushButton(horizontal_layout_widget)
        new_user_button.setObjectName("new_user_button")
        horizontal_layout.addWidget(new_user_button)
        new_user_button.setText("New User")

        delete_user_button = QtWidgets.QPushButton(horizontal_layout_widget)
        delete_user_button.setObjectName("delete_user_button")
        horizontal_layout.addWidget(delete_user_button)
        delete_user_button.setText("Delete User")

        total_users_label = QtWidgets.QLabel(users_tab)
        total_users_label.setGeometry(QtCore.QRect(10, 690, 101, 16))
        total_users_label.setObjectName("total_users_label")
        total_users_label.setText("Total Users: ")

        total_users_value_label = QtWidgets.QLabel(users_tab)
        total_users_value_label.setGeometry(QtCore.QRect(130, 690, 121, 16))
        total_users_value_label.setObjectName("total_users_value_label")
        total_users_value_label.setText("Unknown")

    def init_user_roles_tab(self, tab_widget):
        user_roles_tab = QtWidgets.QWidget()
        user_roles_tab.setObjectName("user_roles_tab")
        tab_widget.addTab(user_roles_tab, "User Roles")

        role_selection_box = QtWidgets.QComboBox(user_roles_tab)
        role_selection_box.setGeometry(QtCore.QRect(20, 80, 461, 22))
        role_selection_box.setObjectName("role_selection_box")

        horizontalLayoutWidget_2 = QtWidgets.QWidget(user_roles_tab)
        horizontalLayoutWidget_2.setGeometry(QtCore.QRect(500, 70, 411, 41))
        horizontalLayoutWidget_2.setObjectName("horizontalLayoutWidget_2")

        horizontalLayout_2 = QtWidgets.QHBoxLayout(horizontalLayoutWidget_2)
        horizontalLayout_2.setContentsMargins(0, 0, 0, 0)
        horizontalLayout_2.setObjectName("horizontalLayout_2")

        submit_role_button = QtWidgets.QPushButton(horizontalLayoutWidget_2)
        submit_role_button.setObjectName("submit_role_button")
        horizontalLayout_2.addWidget(submit_role_button)
        submit_role_button.setText("Submit")

        clone_role_button = QtWidgets.QPushButton(horizontalLayoutWidget_2)
        clone_role_button.setObjectName("clone_role_button")
        horizontalLayout_2.addWidget(clone_role_button)
        clone_role_button.setText("Clone Role")

        new_role_button = QtWidgets.QPushButton(horizontalLayoutWidget_2)
        new_role_button.setObjectName("new_role_button")
        horizontalLayout_2.addWidget(new_role_button)
        new_role_button.setText("New Role")

        delete_role_button = QtWidgets.QPushButton(horizontalLayoutWidget_2)
        delete_role_button.setObjectName("delete_role_button")
        horizontalLayout_2.addWidget(delete_role_button)
        delete_role_button.setText("Delete Role")

        role_group_box = QtWidgets.QGroupBox(user_roles_tab)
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
        role_enabled_checkbox.setGeometry(QtCore.QRect(180, 80, 31, 21))
        role_enabled_checkbox.setText("")
        role_enabled_checkbox.setObjectName("role_enabled_checkbox")

        role_name_text = QtWidgets.QPlainTextEdit(role_group_box)
        role_name_text.setGeometry(QtCore.QRect(180, 40, 441, 31))
        role_name_text.setObjectName("role_name_text")

        date_created_value_label = QtWidgets.QLabel(role_group_box)
        date_created_value_label.setGeometry(QtCore.QRect(180, 110, 231, 16))
        date_created_value_label.setObjectName("date_created_value_label")
        date_created_value_label.setText("Never")

        access_all_plugins_checkbox = QtWidgets.QCheckBox(role_group_box)
        access_all_plugins_checkbox.setGeometry(QtCore.QRect(700, 200, 171, 21))
        access_all_plugins_checkbox.setObjectName("access_all_plugins_checkbox")
        access_all_plugins_checkbox.setText("Access All Plug-Ins")

        subscribe_feeds_checkbox = QtWidgets.QCheckBox(role_group_box)
        subscribe_feeds_checkbox.setGeometry(QtCore.QRect(520, 220, 171, 21))
        subscribe_feeds_checkbox.setObjectName("subscribe_feeds_checkbox")
        subscribe_feeds_checkbox.setText("Feeds Subscribe")

        limit_daily_connections_checkbox = QtWidgets.QCheckBox(role_group_box)
        limit_daily_connections_checkbox.setGeometry(QtCore.QRect(40, 390, 171, 21))
        limit_daily_connections_checkbox.setObjectName("limit_daily_connections_checkbox")
        limit_daily_connections_checkbox.setText("Limit Daily Connections")

        edit_user_roles_checkbox = QtWidgets.QCheckBox(role_group_box)
        edit_user_roles_checkbox.setGeometry(QtCore.QRect(220, 300, 191, 21))
        edit_user_roles_checkbox.setObjectName("edit_user_roles_checkbox")
        edit_user_roles_checkbox.setText("Edit User Roles")

        edit_users_checkbox = QtWidgets.QCheckBox(role_group_box)
        edit_users_checkbox.setGeometry(QtCore.QRect(220, 260, 191, 21))
        edit_users_checkbox.setObjectName("edit_users_checkbox")
        edit_users_checkbox.setText("Edit Users")

        limit_connection_time_checkbox = QtWidgets.QCheckBox(role_group_box)
        limit_connection_time_checkbox.setGeometry(QtCore.QRect(40, 350, 171, 21))
        limit_connection_time_checkbox.setObjectName("limit_connection_time_checkbox")
        limit_connection_time_checkbox.setText("Limit Connection Time")

        connect_remotely_checkbox = QtWidgets.QCheckBox(role_group_box)
        connect_remotely_checkbox.setGeometry(QtCore.QRect(700, 220, 141, 21))
        connect_remotely_checkbox.setObjectName("connect_remotely_checkbox")
        connect_remotely_checkbox.setText("Connect Remotely")

        edit_properties_checkbox = QtWidgets.QCheckBox(role_group_box)
        edit_properties_checkbox.setGeometry(QtCore.QRect(220, 220, 191, 21))
        edit_properties_checkbox.setObjectName("edit_properties_checkbox")
        edit_properties_checkbox.setText("Edit Properties")

        user_lookup_checkbox = QtWidgets.QCheckBox(role_group_box)
        user_lookup_checkbox.setGeometry(QtCore.QRect(520, 280, 141, 21))
        user_lookup_checkbox.setObjectName("user_lookup_checkbox")
        user_lookup_checkbox.setText("User Lookup")

        post_messages_checkbox = QtWidgets.QCheckBox(role_group_box)
        post_messages_checkbox.setGeometry(QtCore.QRect(520, 260, 151, 21))
        post_messages_checkbox.setObjectName("post_messages_checkbox")
        post_messages_checkbox.setText("Post Messages")

        super_admin_checkbox = QtWidgets.QCheckBox(role_group_box)
        super_admin_checkbox.setGeometry(QtCore.QRect(40, 200, 151, 21))
        super_admin_checkbox.setObjectName("super_admin_checkbox")
        super_admin_checkbox.setText("Is Super Admin")

        edit_system_properties_checkbox = QtWidgets.QCheckBox(role_group_box)
        edit_system_properties_checkbox.setGeometry(QtCore.QRect(40, 240, 161, 21))
        edit_system_properties_checkbox.setObjectName("edit_system_properties_checkbox")
        edit_system_properties_checkbox.setText("Edit System Properties")

        edit_plugins_checkbox = QtWidgets.QCheckBox(role_group_box)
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
        minutes_per_connection_text.setGeometry(QtCore.QRect(430, 340, 101, 31))
        minutes_per_connection_text.setObjectName("minutes_per_connection_text")

        daily_connections_text = QtWidgets.QPlainTextEdit(role_group_box)
        daily_connections_text.setGeometry(QtCore.QRect(430, 380, 101, 31))
        daily_connections_text.setObjectName("daily_connections_text")

        accessible_plugins_list = QtWidgets.QListWidget(role_group_box)
        accessible_plugins_list.setGeometry(QtCore.QRect(40, 460, 341, 321))
        accessible_plugins_list.setObjectName("accessible_plugins_list")

        unaccessible_plugins_list = QtWidgets.QListWidget(role_group_box)
        unaccessible_plugins_list.setGeometry(QtCore.QRect(540, 460, 341, 321))
        unaccessible_plugins_list.setObjectName("unaccessible_plugins_list")

        access_plugin_add_button = QtWidgets.QPushButton(role_group_box)
        access_plugin_add_button.setGeometry(QtCore.QRect(400, 560, 119, 26))
        access_plugin_add_button.setObjectName("access_plugin_add_button")
        access_plugin_add_button.setText("<<")

        access_plugin_remove_button = QtWidgets.QPushButton(role_group_box)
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
        view_system_properties_checkbox.setGeometry(QtCore.QRect(40, 220, 171, 21))
        view_system_properties_checkbox.setObjectName("view_system_properties_checkbox")
        view_system_properties_checkbox.setText("View System Properties")

        view_properties_checkbox = QtWidgets.QCheckBox(role_group_box)
        view_properties_checkbox.setGeometry(QtCore.QRect(220, 200, 141, 21))
        view_properties_checkbox.setObjectName("view_properties_checkbox")
        view_properties_checkbox.setText("View Properties")

        view_plugins_checkbox = QtWidgets.QCheckBox(role_group_box)
        view_plugins_checkbox.setGeometry(QtCore.QRect(40, 260, 141, 21))
        view_plugins_checkbox.setObjectName("view_plugins_checkbox")
        view_plugins_checkbox.setText("View Plug-Ins")

        view_messages_checkbox = QtWidgets.QCheckBox(role_group_box)
        view_messages_checkbox.setGeometry(QtCore.QRect(520, 240, 141, 21))
        view_messages_checkbox.setObjectName("view_messages_checkbox")
        view_messages_checkbox.setText("View Messages")

        view_feeds_checkbox = QtWidgets.QCheckBox(role_group_box)
        view_feeds_checkbox.setGeometry(QtCore.QRect(520, 200, 141, 21))
        view_feeds_checkbox.setObjectName("view_feeds_checkbox")
        view_feeds_checkbox.setText("View Feeds")

        view_user_roles_checkbox = QtWidgets.QCheckBox(role_group_box)
        view_user_roles_checkbox.setGeometry(QtCore.QRect(220, 280, 141, 21))
        view_user_roles_checkbox.setObjectName("view_user_roles_checkbox")
        view_user_roles_checkbox.setText("View User Roles")

        view_users_checkbox = QtWidgets.QCheckBox(role_group_box)
        view_users_checkbox.setGeometry(QtCore.QRect(220, 240, 141, 21))
        view_users_checkbox.setObjectName("view_users_checkbox")
        view_users_checkbox.setText("View Users")

    def get_system_properties(self):
        payload = self.service.read_properties_by_group("system")
        self.system_properties = extract_system_property_model(payload)

        self.tabWidget.findChild(QtWidgets.QPlainTextEdit, "system_name_edit").setPlainText(
            self.system_properties.get_system_name()[1])
        self.tabWidget.findChild(QtWidgets.QPlainTextEdit, "system_description_edit").setPlainText(
            self.system_properties.get_description()[1])
        self.tabWidget.findChild(QtWidgets.QPlainTextEdit, "system_info_edit").setPlainText(
            self.system_properties.get_system_information()[1])
        self.tabWidget.findChild(QtWidgets.QLabel, "version_text").setText(
            self.system_properties.get_subspace_version()[1])
        if self.system_properties.get_system_banner()[1] is not None:
            self.tabWidget.findChild(DragAndDropViewer, "system_banner_view").base64_to_image(
                self.system_properties.get_system_banner()[1])
        self.tabWidget.findChild(QtWidgets.QPlainTextEdit, "owner_name_edit").setPlainText(
            self.system_properties.get_owner_name()[1])
        if self.system_properties.get_owner_avatar()[1] is not None:
            self.tabWidget.findChild(DragAndDropViewer, "owner_avatar_view").base64_to_image(
                self.system_properties.get_owner_avatar()[1])

    def update_system_properties(self):
        new_system_properties = SystemProperties()
        new_system_properties.set_system_name(
            self.system_properties.get_system_name()[0],
            self.tabWidget.findChild(QtWidgets.QPlainTextEdit, "system_name_edit").toPlainText())
        new_system_properties.set_description(
            self.system_properties.get_description()[0],
            self.tabWidget.findChild(QtWidgets.QPlainTextEdit, "system_description_edit").toPlainText())
        new_system_properties.set_system_information(
            self.system_properties.get_system_information()[0],
            self.tabWidget.findChild(QtWidgets.QPlainTextEdit, "system_info_edit").toPlainText())
        new_system_properties.set_owner_name(
            self.system_properties.get_owner_name()[0],
            self.tabWidget.findChild(QtWidgets.QPlainTextEdit, "owner_name_edit").toPlainText())
        new_system_properties.set_system_banner(
            self.system_properties.get_system_banner()[0],
            self.tabWidget.findChild(DragAndDropViewer, "system_banner_view").image_to_base64())
        new_system_properties.set_owner_avatar(
            self.system_properties.get_owner_avatar()[0],
            self.tabWidget.findChild(DragAndDropViewer, "owner_avatar_view").image_to_base64())

        if self.service.send_update_system_info(self.system_properties, new_system_properties):
            self.get_system_properties()

    def get_plugins(self):
        self.is_accepting_user_input = False
        payload = self.service.read_properties_by_group("plugins")
        table_widget = self.tabWidget.findChild(QtWidgets.QTableWidget, "plugins_table_widget")
        if payload["Properties"] is not None:
            table_widget.setRowCount(len(payload["Properties"]))
            for i in range(len(payload["Properties"])):
                populate_id_in_table_row(table_widget, payload, i)
                decoded_value = base64.b64decode(payload["Properties"][i]["Value"])
                plugin_data = json.loads(decoded_value)
                table_widget.setItem(i, 2, QTableWidgetItem(plugin_data["Version"]))
                table_widget.setItem(i, 3, QTableWidgetItem(plugin_data["Key"]))
                table_widget.setItem(i, 4, QTableWidgetItem(plugin_data["Description"]))
                table_widget.setRowHeight(i, 10)

        table_widget.resizeColumnsToContents()
        self.is_accepting_user_input = True

    def add_plugin(self):
        name, name_done = QtWidgets.QInputDialog.getText(self, 'Add Plugin Name', 'Name:')
        version, version_done = QtWidgets.QInputDialog.getText(self, 'Add Plugin Version', 'Version:')
        key, key_done = QtWidgets.QInputDialog.getText(self, 'Add Plugin Key', 'Key:')
        description, description_done = QtWidgets.QInputDialog.getText(self, 'Add Plugin Description', 'Description:')

        if name_done and version_done and key_done and description_done and name != "" and version != "" \
                and key != "" and description != "":
            self.service.send_add_plugin(name, version, key, description)
            self.get_plugins()

    def plugin_cell_modified(self, item):
        table_widget = self.tabWidget.findChild(QtWidgets.QTableWidget, "plugins_table_widget")
        if self.is_accepting_user_input:
            self.service.send_update_plugin(
                               table_widget.item(item.row(), 0).text(),
                               table_widget.item(item.row(), 1).text(),
                               table_widget.item(item.row(), 2).text(),
                               table_widget.item(item.row(), 3).text(),
                               table_widget.item(item.row(), 4).text())
            self.get_plugins()

    def plugin_item_selection_change(self):
        table_widget = self.tabWidget.findChild(QtWidgets.QTableWidget, "plugins_table_widget")
        delete_button = self.tabWidget.findChild(QtWidgets.QPushButton, "plugin_delete_button")
        delete_button.setEnabled(len(table_widget.selectedItems()) == 1)

    def delete_plugin(self):
        table_widget = self.tabWidget.findChild(QtWidgets.QTableWidget, "plugins_table_widget")
        self.service.send_delete_plugin(table_widget.item(table_widget.selectedItems()[0].row(), 1).text())
        self.get_plugins()

    def get_properties(self):
        self.is_accepting_user_input = False
        payload = self.service.read_properties_by_group("properties")
        table_widget = self.tabWidget.findChild(QtWidgets.QTableWidget, "tableWidget")
        if payload["Properties"] is not None:
            table_widget.setRowCount(len(payload["Properties"]))
            for i in range(len(payload["Properties"])):
                populate_id_in_table_row(table_widget, payload, i)
                table_widget.item(i, 1).setFlags(QtCore.Qt.ItemIsEnabled)
                table_widget.setItem(i, 2, QTableWidgetItem(payload["Properties"][i]["Value"]))
                table_widget.setRowHeight(i, 10)

        table_widget.resizeColumnsToContents()
        self.is_accepting_user_input = True

    def add_property(self):
        name, name_done = QtWidgets.QInputDialog.getText(self, 'Add Property Name', 'Property Name:')
        value, value_done = QtWidgets.QInputDialog.getText(self, 'Add Property Value', 'Property Value:')
        if name_done and value_done and name != "" and value != "":
            self.service.send_add_property(name, value)
            self.get_properties()

    def delete_property(self):
        table_widget = self.tabWidget.findChild(QtWidgets.QTableWidget, "tableWidget")
        self.service.send_delete_property(table_widget.item(table_widget.selectedItems()[0].row(), 1).text())
        self.get_properties()

    def property_cell_modified(self, item):
        table_widget = self.tabWidget.findChild(QtWidgets.QTableWidget, "tableWidget")
        if self.is_accepting_user_input and item.column() == 2:
            self.service.send_update_property(
                                 table_widget.item(item.row(), 0).text(),
                                 table_widget.item(item.row(), 1).text(),
                                 item.text())
            self.get_properties()

    def property_item_selection_change(self):
        table_widget = self.tabWidget.findChild(QtWidgets.QTableWidget, "tableWidget")
        delete_button = self.tabWidget.findChild(QtWidgets.QPushButton, "delete_button")
        delete_button.setEnabled(len(table_widget.selectedItems()) == 1)

    def set_socket(self, s):
        self.s = s
        self.service = PropertiesService(self.s)

        self.get_properties()
        self.get_system_properties()
        self.get_plugins()
