from PyQt5 import QtCore, QtWidgets
from PyQt5.QtWidgets import QWidget

from controller.admin_controller import AdminController
from view.custom_ui_components.admin.tabs.plugins_tab_widget import PluginsTab
from view.custom_ui_components.admin.tabs.properties_tab_widget import PropertiesTab
from view.custom_ui_components.admin.tabs.role_authorization_tab_widget import RoleAuthorizationTab
from view.custom_ui_components.admin.tabs.system_properties_tab_widget import SystemPropertiesTab
from view.custom_ui_components.admin.tabs.user_roles_tab_widget import UserRolesTab
from view.custom_ui_components.admin.tabs.users_tab_widget import UsersTab
from view.custom_ui_components.admin.welcome_editor import WelcomeEditWindow


class UiAdminWindow(QWidget):

    def __init__(self, admin_controller: AdminController, welcome_edit_window: WelcomeEditWindow):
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

        SystemPropertiesTab(self.tab_widget, admin_controller, welcome_edit_window)
        RoleAuthorizationTab(self.tab_widget, admin_controller)
        PropertiesTab(self.tab_widget, admin_controller)
        PluginsTab(self.tab_widget, admin_controller)
        UsersTab(self.tab_widget, admin_controller)
        UserRolesTab(self.tab_widget, admin_controller)

        self.tab_widget.setCurrentIndex(0)
        QtCore.QMetaObject.connectSlotsByName(self)
