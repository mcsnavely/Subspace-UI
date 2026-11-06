from PyQt5 import QtCore, QtWidgets
from PyQt5.QtWidgets import QWidget

from controller.admin_controller import AdminController
from view.custom_ui_components.admin.tabs.files_tab_widget import FilesTab
from view.custom_ui_components.admin.tabs.plugins_tab_widget import PluginsTab
from view.custom_ui_components.admin.tabs.properties_tab_widget import PropertiesTab
from view.custom_ui_components.admin.tabs.role_authorization_tab_widget import RoleAuthorizationTab
from view.custom_ui_components.admin.tabs.system_properties_tab_widget import SystemPropertiesTab
from view.custom_ui_components.admin.tabs.user_roles_tab_widget import UserRolesTab
from view.custom_ui_components.admin.tabs.users_tab_widget import UsersTab
from view.custom_ui_components.admin.welcome_editor import WelcomeEditWindow


class AdminTabWidget(QtWidgets.QTabWidget):
    """Let the active page, rather than hidden pages, constrain window height."""

    def __init__(self, parent):
        super().__init__(parent)
        self.currentChanged.connect(self.updateGeometry)

    def minimumSizeHint(self):
        size = super().minimumSizeHint()
        page = self.currentWidget()
        if page is not None:
            tallest_page = max(self.widget(index).minimumSizeHint().height()
                               for index in range(self.count()))
            size.setHeight(size.height() - tallest_page + page.minimumSizeHint().height())
        return size


class UiAdminWindow(QWidget):

    def __init__(self, admin_controller: AdminController, welcome_edit_window: WelcomeEditWindow):
        super().__init__()

        self.setObjectName("AdminWindow")
        self.setWindowTitle("Admin")
        self.resize(640, 650)
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.centralwidget = QtWidgets.QWidget(self)
        self.centralwidget.setObjectName("centralwidget")
        layout.addWidget(self.centralwidget)
        content_layout = QtWidgets.QVBoxLayout(self.centralwidget)
        content_layout.setContentsMargins(0, 0, 0, 0)

        self.tab_widget = AdminTabWidget(self.centralwidget)
        content_layout.addWidget(self.tab_widget)
        self.tab_widget.setUsesScrollButtons(True)
        self.tab_widget.setElideMode(QtCore.Qt.ElideRight)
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
        FilesTab(self.tab_widget, admin_controller)

        self.tab_widget.setCurrentIndex(0)
        QtCore.QMetaObject.connectSlotsByName(self)
