# -*- coding: utf-8 -*-

import base64
import json

from PyQt5 import QtCore, QtWidgets
from PyQt5.QtWidgets import QWidget, QTableWidgetItem


def create_socket_message(request_id, target_key, target_action, payload):
    payload_bytes = payload.encode("ascii")
    base64_bytes = base64.b64encode(payload_bytes)
    return b'{"originalRequestId":"","' + request_id.encode("ascii") + \
           b'":"chg_prop_1","originator":"",' \
           b'"originatorType":0,"targetType":0,"targetKey":"' + target_key.encode("ascii") + \
           b'","targetAction":"' + target_action.encode("ascii") + \
           b'","payLoadType":0,"payload":"' + base64_bytes + b'"}\n'


class Ui_AdminWindow(QWidget):
    s = None
    is_accepting_user_input = False

    def __init__(self):
        super().__init__()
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
        properties_tab  = self.tabWidget.findChild(QtWidgets.QWidget, "properties_tab")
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

    def init_system_tab(self, tab_widget):
        system_tab = QtWidgets.QWidget()
        system_tab.setObjectName("system_tab")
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

    def get_properties(self):
        self.is_accepting_user_input = False
        payload = '{"PropertyName":"","GroupId":0,"GroupName":"properties","Properties":null}'
        get_property_message = \
            create_socket_message("get_props_1", "AdminComponent", "GET_GROUP_PROPERTIES", payload)

        self.s.sendall(get_property_message)
        resp = self.s.recv(4096)
        print(resp)
        resp_json = json.loads(resp)
        resp_json["payload"] = base64.b64decode(resp_json["payload"]).decode('utf-8')
        payload = json.loads(resp_json["payload"])
        print(resp_json["payload"])

        table_widget = self.tabWidget.findChild(QtWidgets.QTableWidget, "tableWidget")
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

    def add_property(self):
        name, name_done = QtWidgets.QInputDialog.getText(self, 'Add Property Name', 'Property Name:')
        value, value_done = QtWidgets.QInputDialog.getText(self, 'Add Property Value', 'Property Value:')

        if name_done and value_done and name != "" and value != "":
            payload = '{"PropertyName":"","GroupId":0,"GroupName":"Testing","Properties":[{' \
                      '"Id":0,"Name":"' + name + '","GroupId":1,"GroupName":"","Value":"' + value + '"}]}'
            add_property_message = \
                create_socket_message("add_prop_1", "AdminComponent", "CREATE_NAMED_PROPERTIES", payload)

            self.s.sendall(add_property_message)
            resp = self.s.recv(4096)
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
        resp = self.s.recv(4096)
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
            resp = self.s.recv(4096)
            print(resp)
            self.get_properties()

    def item_selection_change(self):
        table_widget = self.tabWidget.findChild(QtWidgets.QTableWidget, "tableWidget")
        delete_button = self.tabWidget.findChild(QtWidgets.QPushButton, "delete_button")
        delete_button.setEnabled(len(table_widget.selectedItems()) == 1)

    def set_socket(self, s):
        self.s = s
        self.get_properties()

