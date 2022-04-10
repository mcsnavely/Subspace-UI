# -*- coding: utf-8 -*-

import base64
import json

from PyQt5 import QtCore, QtWidgets
from PyQt5.QtWidgets import QWidget, QTableWidgetItem

from custom_ui_components.drag_and_drop_viewer import DragAndDropViewer
from data_transfer_objects.system_properties import SystemProperties
from services.properties import read_properties_by_group, extract_system_property_model, \
    send_add_plugin, send_update_plugin, send_delete_plugin, send_add_property, send_delete_property, \
    send_update_property, send_update_system_info


# TODO: finish up designing the UI for User and User Role tabs

def populate_id_in_table_row(table_widget, payload, row):
    table_widget.setItem(row, 0, QTableWidgetItem(str(payload["Properties"][row]["Id"])))
    table_widget.item(row, 0).setFlags(QtCore.Qt.ItemIsEnabled)
    table_widget.setItem(row, 1, QTableWidgetItem(payload["Properties"][row]["Name"]))


class Ui_AdminWindow(QWidget):
    s = None
    is_accepting_user_input = False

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

    def init_user_roles_tab(self, tab_widget):
        user_roles_tab = QtWidgets.QWidget()
        user_roles_tab.setObjectName("user_roles_tab")
        tab_widget.addTab(user_roles_tab, "User Roles")

    def get_system_properties(self):
        payload = read_properties_by_group(self.s, "system")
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

        if send_update_system_info(self.s, self.system_properties, new_system_properties):
            self.get_system_properties()

    def get_plugins(self):
        self.is_accepting_user_input = False
        payload = read_properties_by_group(self.s, "plugins")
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
            send_add_plugin(self.s, name, version, key, description)
            self.get_plugins()

    def plugin_cell_modified(self, item):
        table_widget = self.tabWidget.findChild(QtWidgets.QTableWidget, "plugins_table_widget")
        if self.is_accepting_user_input:
            send_update_plugin(self.s,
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
        send_delete_plugin(self.s, table_widget.item(table_widget.selectedItems()[0].row(), 1).text())
        self.get_plugins()

    def get_properties(self):
        self.is_accepting_user_input = False
        payload = read_properties_by_group(self.s, "properties")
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
            send_add_property(self.s, name, value)
            self.get_properties()

    def delete_property(self):
        table_widget = self.tabWidget.findChild(QtWidgets.QTableWidget, "tableWidget")
        send_delete_property(self.s, table_widget.item(table_widget.selectedItems()[0].row(), 1).text())
        self.get_properties()

    def property_cell_modified(self, item):
        table_widget = self.tabWidget.findChild(QtWidgets.QTableWidget, "tableWidget")
        if self.is_accepting_user_input and item.column() == 2:
            send_update_property(self.s,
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
        self.get_properties()
        self.get_system_properties()
        self.get_plugins()
