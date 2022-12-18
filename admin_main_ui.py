# -*- coding: utf-8 -*-

from PyQt5 import QtCore, QtWidgets
from PyQt5.QtWidgets import QWidget

from view.custom_ui_components.plugins_tab_widget import PluginsTab
from view.custom_ui_components.properties_tab_widget import PropertiesTab
from view.custom_ui_components.system_properties_tab_widget import SystemPropertiesTab
from view.custom_ui_components.user_roles_tab_widget import UserRolesTab
from view.custom_ui_components.users_tab_widget import UsersTab


class UiAdminWindow(QWidget):

    def __init__(self, admin_controller):
        super().__init__()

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

        # todo -- convert the following tabs to the new MVC architecture
        SystemPropertiesTab(self.tab_widget, admin_controller)  # [X] model, [X] view, [X] controller, [X] service
        PropertiesTab(self.tab_widget, admin_controller)        # [X] model, [X] view, [X] controller, [X] service
        PluginsTab(self.tab_widget, service)                    # [ ] model, [ ] view, [ ] controller, [ ] service
        UsersTab(self.tab_widget, service)                      # [ ] model, [ ] view, [ ] controller, [ ] service
        UserRolesTab(self.tab_widget, service)                  # [ ] model, [ ] view, [ ] controller, [ ] service

        self.tab_widget.setCurrentIndex(0)
        QtCore.QMetaObject.connectSlotsByName(self)
