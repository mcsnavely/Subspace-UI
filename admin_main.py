# -*- coding: utf-8 -*-

import base64
import json

from PyQt5 import QtCore, QtWidgets
from PyQt5.QtWidgets import QWidget, QTableWidgetItem

from custom_ui_components.drag_and_drop_viewer import DragAndDropViewer
from data_transfer_objects.system_properties import SystemProperties


def create_socket_message(request_id, target_key, target_action, payload):
    payload_bytes = payload.encode("ascii")
    base64_bytes = base64.b64encode(payload_bytes)
    return b'{"originalRequestId":"","' + request_id.encode("ascii") + \
           b'":"chg_prop_1","originator":"",' \
           b'"originatorType":0,"targetType":0,"targetKey":"' + target_key.encode("ascii") + \
           b'","targetAction":"' + target_action.encode("ascii") + \
           b'","payLoadType":0,"payload":"' + base64_bytes + b'"}\n'


def find_value_in_properties(properties_list, property_name):
    for i in range(len(properties_list)):
        if properties_list[i]["Name"] == property_name:
            return properties_list[i]["Id"], properties_list[i]["Value"]
    return None


class Ui_AdminWindow(QWidget):
    s = None
    is_accepting_user_input = False

    def __init__(self):
        super().__init__()
        self.system_properties = SystemProperties()

        self.setObjectName("AdminWindow")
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
        self.init_user_roles_tav(self.tabWidget)

        self.retranslateUi(self)
        self.tabWidget.setCurrentIndex(2)
        QtCore.QMetaObject.connectSlotsByName(self)

    def retranslateUi(self, AdminWindow):
        _translate = QtCore.QCoreApplication.translate

        system_tab = self.tabWidget.findChild(QtWidgets.QWidget, "system_tab")
        plugins_tab = self.tabWidget.findChild(QtWidgets.QWidget, "plugins_tab")
        properties_tab = self.tabWidget.findChild(QtWidgets.QWidget, "properties_tab")
        users_tab = self.tabWidget.findChild(QtWidgets.QWidget, "users_tab")
        user_roles_tab = self.tabWidget.findChild(QtWidgets.QWidget, "user_roles_tab")
        table_widget = self.tabWidget.findChild(QtWidgets.QTableWidget, "tableWidget")
        add_button = self.tabWidget.findChild(QtWidgets.QPushButton, "add_button")
        delete_button = self.tabWidget.findChild(QtWidgets.QPushButton, "delete_button")

        AdminWindow.setWindowTitle(_translate("AdminWindow", "Admin"))

        table_widget.setSortingEnabled(True)
        add_button.setText(_translate("AdminWindow", "Add"))
        delete_button.setText(_translate("AdminWindow", "Delete"))

        self.tabWidget.setTabText(self.tabWidget.indexOf(system_tab), _translate("AdminWindow", "System"))
        self.tabWidget.setTabText(self.tabWidget.indexOf(plugins_tab), _translate("AdminWindow", "Plugins"))
        self.tabWidget.setTabText(self.tabWidget.indexOf(properties_tab), _translate("AdminWindow", "Properties"))
        self.tabWidget.setTabText(self.tabWidget.indexOf(users_tab), _translate("AdminWindow", "Users"))
        self.tabWidget.setTabText(self.tabWidget.indexOf(user_roles_tab), _translate("AdminWindow", "User Roles"))

        self.tabWidget.findChild(QtWidgets.QWidget, "system_info_submit_button").setText(
            _translate("AdminWindow", "Submit"))
        self.tabWidget.findChild(QtWidgets.QWidget, "groupBox").setTitle(_translate("AdminWindow", "System Properties"))
        self.tabWidget.findChild(QtWidgets.QWidget, "system_name_label").setText(
            _translate("AdminWindow", "System Name: "))
        self.tabWidget.findChild(QtWidgets.QWidget, "system_description_label").setText(
            _translate("AdminWindow", "Description: "))
        self.tabWidget.findChild(QtWidgets.QWidget, "system_info_label").setText(
            _translate("AdminWindow", "System Info: "))
        self.tabWidget.findChild(QtWidgets.QWidget, "version_label").setText(
            _translate("AdminWindow", "Subspace Version: "))
        self.tabWidget.findChild(QtWidgets.QWidget, "version_text").setText(_translate("AdminWindow", "Version Label"))
        self.tabWidget.findChild(QtWidgets.QWidget, "system_banner_label").setText(
            _translate("AdminWindow", "System Banner:"))
        self.tabWidget.findChild(QtWidgets.QWidget, "owner_name_label").setText(
            _translate("AdminWindow", "Owner Name: "))
        self.tabWidget.findChild(QtWidgets.QWidget, "owner_avatar_label").setText(
            _translate("AdminWindow", "Owner Avatar: "))

    def init_system_tab(self, tab_widget):
        system_tab = QtWidgets.QWidget()
        system_tab.setObjectName("system_tab")
        system_tab.setAcceptDrops(True)

        system_tab = QtWidgets.QWidget()
        system_tab.setObjectName("system_tab")

        system_info_submit_button = QtWidgets.QPushButton(system_tab)
        system_info_submit_button.setGeometry(QtCore.QRect(10, 800, 81, 26))
        system_info_submit_button.setObjectName("system_info_submit_button")
        system_info_submit_button.clicked.connect(self.update_system_info)

        groupBox = QtWidgets.QGroupBox(system_tab)
        groupBox.setGeometry(QtCore.QRect(20, 30, 923, 749))
        groupBox.setObjectName("groupBox")

        system_name_label = QtWidgets.QLabel(groupBox)
        system_name_label.setGeometry(QtCore.QRect(30, 50, 92, 28))
        system_name_label.setObjectName("system_name_label")

        system_name_edit = QtWidgets.QPlainTextEdit(groupBox)
        system_name_edit.setGeometry(QtCore.QRect(130, 50, 751, 31))
        system_name_edit.setObjectName("system_name_edit")

        system_description_label = QtWidgets.QLabel(groupBox)
        system_description_label.setGeometry(QtCore.QRect(30, 90, 81, 16))
        system_description_label.setObjectName("system_description_label")

        system_description_edit = QtWidgets.QPlainTextEdit(groupBox)
        system_description_edit.setGeometry(QtCore.QRect(130, 90, 751, 131))
        system_description_edit.setObjectName("system_description_edit")

        system_info_label = QtWidgets.QLabel(groupBox)
        system_info_label.setGeometry(QtCore.QRect(30, 230, 81, 16))
        system_info_label.setObjectName("system_info_label")

        system_info_edit = QtWidgets.QPlainTextEdit(groupBox)
        system_info_edit.setGeometry(QtCore.QRect(130, 230, 751, 51))
        system_info_edit.setObjectName("system_info_edit")

        version_label = QtWidgets.QLabel(groupBox)
        version_label.setGeometry(QtCore.QRect(30, 300, 131, 16))
        version_label.setObjectName("version_label")

        version_text = QtWidgets.QLabel(groupBox)
        version_text.setGeometry(QtCore.QRect(160, 300, 711, 16))
        version_text.setObjectName("version_text")

        system_banner_label = QtWidgets.QLabel(groupBox)
        system_banner_label.setGeometry(QtCore.QRect(30, 330, 111, 16))
        system_banner_label.setObjectName("system_banner_label")

        system_banner_view = DragAndDropViewer(groupBox)
        system_banner_view.setGeometry(QtCore.QRect(30, 360, 861, 151))
        system_banner_view.setObjectName("system_banner_view")
        system_banner_view.setAcceptDrops(True)

        owner_name_label = QtWidgets.QLabel(groupBox)
        owner_name_label.setGeometry(QtCore.QRect(30, 530, 91, 16))
        owner_name_label.setObjectName("owner_name_label")

        owner_avatar_label = QtWidgets.QLabel(groupBox)
        owner_avatar_label.setGeometry(QtCore.QRect(30, 600, 91, 16))
        owner_avatar_label.setObjectName("owner_avatar_label")

        owner_avatar_view = DragAndDropViewer(groupBox)
        owner_avatar_view.setGeometry(QtCore.QRect(130, 600, 171, 121))
        owner_avatar_view.setObjectName("owner_avatar_view")
        owner_avatar_view.setAcceptDrops(True)

        owner_name_edit = QtWidgets.QPlainTextEdit(groupBox)
        owner_name_edit.setGeometry(QtCore.QRect(130, 530, 321, 41))
        owner_name_edit.setObjectName("owner_name_edit")

        tab_widget.addTab(system_tab, "")

    def init_plugins_tab(self, tab_widget):
        plugins_tab = QtWidgets.QWidget()
        plugins_tab.setObjectName("plugins_tab")

        tab_widget.addTab(plugins_tab, "")

    def init_properties_tab(self, tab_widget):
        properties_tab = QtWidgets.QWidget(tab_widget)
        properties_tab.setObjectName("properties_tab")

        tableWidget = QtWidgets.QTableWidget(properties_tab)
        tableWidget.setGeometry(QtCore.QRect(10, 30, 941, 911))
        tableWidget.setSizeAdjustPolicy(QtWidgets.QAbstractScrollArea.AdjustToContents)
        tableWidget.setProperty("showDropIndicator", False)
        tableWidget.setDragDropOverwriteMode(False)
        tableWidget.setColumnCount(3)
        tableWidget.setHorizontalHeaderLabels(["Id", "Name", "Value"])
        tableWidget.setObjectName("tableWidget")
        tableWidget.setRowCount(0)
        tableWidget.itemChanged.connect(self.property_cell_modified)
        tableWidget.itemSelectionChanged.connect(self.item_selection_change)
        tableWidget.setWordWrap(True)
        tableWidget.setSortingEnabled(True)

        horizontalLayoutWidget = QtWidgets.QWidget(properties_tab)
        horizontalLayoutWidget.setGeometry(QtCore.QRect(10, 960, 321, 61))
        horizontalLayoutWidget.setObjectName("horizontalLayoutWidget")

        horizontalLayout = QtWidgets.QHBoxLayout(horizontalLayoutWidget)
        horizontalLayout.setContentsMargins(0, 0, 0, 0)
        horizontalLayout.setObjectName("horizontalLayout")

        add_button = QtWidgets.QPushButton(horizontalLayoutWidget)
        add_button.setObjectName("add_button")
        add_button.clicked.connect(self.add_property)
        horizontalLayout.addWidget(add_button)

        delete_button = QtWidgets.QPushButton(horizontalLayoutWidget)
        delete_button.setObjectName("delete_button")
        delete_button.clicked.connect(self.delete_property)
        delete_button.setEnabled(False)
        horizontalLayout.addWidget(delete_button)

        tab_widget.addTab(properties_tab, properties_tab.objectName())

    def init_users_tab(self, tab_widget):
        users_tab = QtWidgets.QWidget()
        users_tab.setObjectName("users_tab")
        tab_widget.addTab(users_tab, "")

    def init_user_roles_tav(self, tab_widget):
        user_roles_tab = QtWidgets.QWidget()
        user_roles_tab.setObjectName("user_roles_tab")
        tab_widget.addTab(user_roles_tab, "")

    def recv_all(self):
        buffer_size = 4096
        resp = b''
        while True:
            data_chunk = self.s.recv(buffer_size)
            if len(data_chunk) == buffer_size:
                resp += data_chunk
            else:
                resp += data_chunk
                break
        return resp

    def read_properties_by_group(self, group_name):
        payload = '{"PropertyName":"","GroupId":0,"GroupName":"' + group_name + '","Properties":null}'
        get_property_message = \
            create_socket_message("get_props_1", "AdminComponent", "GET_GROUP_PROPERTIES", payload)
        self.s.sendall(get_property_message)
        resp = self.recv_all()
        print(resp)
        resp_json = json.loads(resp)
        resp_json["payload"] = base64.b64decode(resp_json["payload"]).decode('utf-8')

        payload = json.loads(resp_json["payload"])
        print(resp_json["payload"])
        return payload

    def get_properties(self):
        self.is_accepting_user_input = False
        payload = self.read_properties_by_group("properties")
        table_widget = self.tabWidget.findChild(QtWidgets.QTableWidget, "tableWidget")
        if payload["Properties"] is not None:
            table_widget.setRowCount(len(payload["Properties"]))
            for i in range(len(payload["Properties"])):
                table_widget.setItem(i, 0, QTableWidgetItem(str(payload["Properties"][i]["Id"])))
                table_widget.item(i, 0).setFlags(QtCore.Qt.ItemIsEnabled)
                table_widget.setItem(i, 1, QTableWidgetItem(payload["Properties"][i]["Name"]))
                table_widget.item(i, 1).setFlags(QtCore.Qt.ItemIsEnabled)
                table_widget.setItem(i, 2, QTableWidgetItem(payload["Properties"][i]["Value"]))
        table_widget.resizeRowsToContents()
        table_widget.resizeColumnsToContents()
        self.is_accepting_user_input = True

    def get_system_properties(self):
        payload = self.read_properties_by_group("system")
        self.system_properties.set_system_name(*find_value_in_properties(payload["Properties"], "SystemName"))
        self.system_properties.set_system_banner(*find_value_in_properties(payload["Properties"], "SystemBanner"))
        self.system_properties.set_system_information(*find_value_in_properties(payload["Properties"], "SystemInfo"))
        self.system_properties.set_description(*find_value_in_properties(payload["Properties"], "SystemDescription"))
        self.system_properties.set_owner_name(*find_value_in_properties(payload["Properties"], "OwnerName"))
        self.system_properties.set_owner_avatar(*find_value_in_properties(payload["Properties"], "OwnerAvatar"))
        self.system_properties.set_subspace_version(*find_value_in_properties(payload["Properties"], "SubspaceVersion"))

        self.tabWidget.findChild(QtWidgets.QPlainTextEdit, "system_name_edit").setPlainText(
            self.system_properties.get_system_name()[1])
        self.tabWidget.findChild(QtWidgets.QPlainTextEdit, "system_description_edit").setPlainText(
            self.system_properties.get_description()[1])
        self.tabWidget.findChild(QtWidgets.QPlainTextEdit, "system_info_edit").setPlainText(
            self.system_properties.get_system_information()[1])
        self.tabWidget.findChild(QtWidgets.QLabel, "version_text").setText(
            self.system_properties.get_subspace_version()[1])
        self.tabWidget.findChild(DragAndDropViewer, "system_banner_view").base64_to_image(
            self.system_properties.get_system_banner()[1])
        self.tabWidget.findChild(QtWidgets.QPlainTextEdit, "owner_name_edit").setPlainText(
            self.system_properties.get_owner_name()[1])
        self.tabWidget.findChild(DragAndDropViewer, "owner_avatar_view").base64_to_image(
            self.system_properties.get_owner_avatar()[1])

    def add_property(self):
        name, name_done = QtWidgets.QInputDialog.getText(self, 'Add Property Name', 'Property Name:')
        value, value_done = QtWidgets.QInputDialog.getText(self, 'Add Property Value', 'Property Value:')

        if name_done and value_done and name != "" and value != "":
            payload = '{"PropertyName":"","GroupId":0,"GroupName":"Testing","Properties":[{' \
                      '"Id":0,"Name":"' + name + '","GroupId":1,"GroupName":"","Value":"' + value + '"}]}'
            add_property_message = \
                create_socket_message("add_prop_1", "AdminComponent", "CREATE_NAMED_PROPERTIES", payload)

            self.s.sendall(add_property_message)
            resp = self.recv_all()
            print(resp)
            self.get_properties()

    def delete_property(self):
        table_widget = self.tabWidget.findChild(QtWidgets.QTableWidget, "tableWidget")
        item = table_widget.selectedItems()[0]
        payload = '{"PropertyName":"","GroupId":1,"GroupName":"Testing","Properties":[{' \
                  '"Id":0,"Name":"' + table_widget.item(item.row(), item.column() - 1).text() + \
                  '","GroupId":0,"GroupName":"","Value":""}]}'
        del_property_message = \
            create_socket_message("del_prop_1", "AdminComponent", "DELETE_NAMED_PROPERTIES", payload)

        self.s.sendall(del_property_message)
        resp = self.recv_all()
        print(resp)
        self.get_properties()

    def property_cell_modified(self, item):
        table_widget = self.tabWidget.findChild(QtWidgets.QTableWidget, "tableWidget")
        if self.is_accepting_user_input and item.column() == 2:
            payload = '{"PropertyName":"","GroupId":0,"GroupName":"Properties","Properties":[{' \
                      '"Id":' + table_widget.item(item.row(), item.column() - 2).text() + \
                      ',"Name":"' + table_widget.item(item.row(), item.column() - 1).text() + \
                      '","GroupId":1,"GroupName":"","Value":"' + item.text() + '"}]}'

            chg_property_message = \
                create_socket_message("chg_prop_1", "AdminComponent", "SET_PROPERTIES_BY_ID", payload)

            self.s.sendall(chg_property_message)
            resp = self.recv_all()
            print(resp)
            self.get_properties()

    def item_selection_change(self):
        table_widget = self.tabWidget.findChild(QtWidgets.QTableWidget, "tableWidget")
        delete_button = self.tabWidget.findChild(QtWidgets.QPushButton, "delete_button")
        delete_button.setEnabled(len(table_widget.selectedItems()) == 1)

    def update_system_info(self):
        payload_template = '{{"PropertyName":"","GroupId":0,"GroupName":"Properties","Properties":[{properties}]}}'
        property_template = '{{"Id":{item_id},"Name":"{name}","GroupId":2,"GroupName":"","Value":"{value}"}},'
        properties = ""

        if self.tabWidget.findChild(QtWidgets.QPlainTextEdit, "system_name_edit").toPlainText() != \
                self.system_properties.get_system_name()[1]:
            properties += property_template.format(item_id=self.system_properties.get_system_name()[0],
                                                   name="SystemName",
                                                   value=self.tabWidget.findChild(QtWidgets.QPlainTextEdit,
                                                                                  "system_name_edit").toPlainText())
        if self.tabWidget.findChild(QtWidgets.QPlainTextEdit, "system_description_edit").toPlainText() != \
                self.system_properties.get_description()[1]:
            properties += property_template.format(item_id=self.system_properties.get_description()[0],
                                                   name="SystemDescription",
                                                   value=self.tabWidget.findChild(QtWidgets.QPlainTextEdit,
                                                                                  "system_description_edit").toPlainText())

        if self.tabWidget.findChild(QtWidgets.QPlainTextEdit, "system_info_edit").toPlainText() != \
                self.system_properties.get_system_information()[1]:
            properties += property_template.format(item_id=self.system_properties.get_system_information()[0],
                                                   name="SystemInfo",
                                                   value=self.tabWidget.findChild(QtWidgets.QPlainTextEdit,
                                                                                  "system_info_edit").toPlainText())

        if self.tabWidget.findChild(QtWidgets.QPlainTextEdit, "owner_name_edit").toPlainText() != \
                self.system_properties.get_system_information()[1]:
            properties += property_template.format(item_id=self.system_properties.get_owner_name()[0],
                                                   name="OwnerName",
                                                   value=self.tabWidget.findChild(QtWidgets.QPlainTextEdit,
                                                                                  "owner_name_edit").toPlainText())

        if self.tabWidget.findChild(DragAndDropViewer, "system_banner_view").image_to_base64() != \
                self.system_properties.get_system_banner()[1]:
            properties += property_template.format(item_id=self.system_properties.get_system_banner()[0],
                                                   name="SystemBanner",
                                                   value=self.tabWidget.findChild(DragAndDropViewer,
                                                                                  "system_banner_view").image_to_base64())

        if self.tabWidget.findChild(DragAndDropViewer, "owner_avatar_view").image_to_base64() != \
                self.system_properties.get_owner_avatar()[1]:
            properties += property_template.format(item_id=self.system_properties.get_owner_avatar()[0],
                                                   name="OwnerAvatar",
                                                   value=self.tabWidget.findChild(DragAndDropViewer,
                                                                                  "owner_avatar_view").image_to_base64())

        properties = properties.rstrip(",")
        if len(properties) > 0:
            payload = payload_template.format(properties=properties)
            message = create_socket_message("upd_sys_prop_1", "AdminComponent", "SET_PROPERTIES_BY_ID", payload)

            self.s.sendall(message)
            resp = self.recv_all()
            print(resp)
            self.get_system_properties()

    def set_socket(self, s):
        self.s = s
        self.get_properties()
        self.get_system_properties()
