# -*- coding: utf-8 -*-

from PyQt5 import QtCore, QtWidgets
from PyQt5.QtWidgets import QWidget

from custom_ui_components.plugins_tab_widget import PluginsTab
from custom_ui_components.properties_tab_widget import PropertiesTab
from custom_ui_components.roles_provider import RolesProvider
from custom_ui_components.system_properties_tab_widget import SystemPropertiesTab
from custom_ui_components.user_roles_tab_widget import UserRolesTab
from custom_ui_components.users_tab_widget import UsersTab
from services.properties import PropertiesService


class UiAdminWindow(QWidget):

    def __init__(self, sock):
        super().__init__()
        service = PropertiesService(sock)
        self.setObjectName("AdminWindow")
        self.setWindowTitle("Admin")
        self.resize(989, 1124)

        self.centralwidget = QtWidgets.QWidget(self)
        self.centralwidget.setObjectName("centralwidget")

        self.tab_widget = QtWidgets.QTabWidget(self.centralwidget)
        self.tab_widget.setGeometry(QtCore.QRect(10, 20, 971, 1071))
        self.tab_widget.setLayoutDirection(QtCore.Qt.LeftToRight)
        self.tab_widget.setTabPosition(QtWidgets.QTabWidget.North)
        self.tab_widget.setTabShape(QtWidgets.QTabWidget.Rounded)
        self.tab_widget.setObjectName("tab_widget")

        SystemPropertiesTab(self.tab_widget, service)
        PropertiesTab(self.tab_widget, service)
        PluginsTab(self.tab_widget, service)
        UsersTab(self.tab_widget, service, RolesProvider(service))
        UserRolesTab(self.tab_widget, service)

        self.tab_widget.setCurrentIndex(0)
        QtCore.QMetaObject.connectSlotsByName(self)
