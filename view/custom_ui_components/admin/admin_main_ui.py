# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtCore, QtWidgets
from PyQt6.QtWidgets import QWidget

from controller.admin_controller import AdminController
from view.custom_ui_components.admin.tabs.files_tab_widget import FilesTab
from view.custom_ui_components.admin.tabs.plugins_tab_widget import PluginsTab
from view.custom_ui_components.admin.tabs.properties_tab_widget import PropertiesTab
from view.custom_ui_components.admin.tabs.role_authorization_tab_widget import RoleAuthorizationTab
from view.custom_ui_components.admin.tabs.system_properties_tab_widget import SystemPropertiesTab
from view.custom_ui_components.admin.tabs.user_roles_tab_widget import UserRolesTab
from view.custom_ui_components.admin.tabs.users_tab_widget import UsersTab
from view.custom_ui_components.admin.welcome_editor import WelcomeEditWindow
from view.custom_ui_components.custom_ui_controls.compact_layout import CompactTabWidget as AdminTabWidget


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
        self.tab_widget.setElideMode(QtCore.Qt.TextElideMode.ElideRight)
        self.tab_widget.setLayoutDirection(QtCore.Qt.LayoutDirection.LeftToRight)
        self.tab_widget.setTabPosition(QtWidgets.QTabWidget.TabPosition.North)
        self.tab_widget.setTabShape(QtWidgets.QTabWidget.TabShape.Rounded)
        self.tab_widget.setObjectName("tab_widget")

        SystemPropertiesTab(self.tab_widget, admin_controller, welcome_edit_window)
        RoleAuthorizationTab(self.tab_widget, admin_controller)
        PropertiesTab(self.tab_widget, admin_controller)
        PluginsTab(self.tab_widget, admin_controller)
        UsersTab(self.tab_widget, admin_controller)
        self.user_roles_tab = UserRolesTab(self.tab_widget, admin_controller)
        FilesTab(self.tab_widget, admin_controller)

        self.tab_widget.setCurrentIndex(0)
        self.tab_widget.currentChanged.connect(lambda _index: self.schedule_minimum_height_sync())
        for index in range(self.tab_widget.count()):
            controller = getattr(self.tab_widget.widget(index), "_compact_layout", None)
            if controller is not None:
                controller.minimum_size_changed.connect(self.schedule_minimum_height_sync)
        self.sync_minimum_height()
        QtCore.QMetaObject.connectSlotsByName(self)

    def showEvent(self, event):
        super().showEvent(event)
        QtCore.QTimer.singleShot(0, self.user_roles_tab.maybe_prompt_for_accepted_role)

    def schedule_minimum_height_sync(self):
        QtCore.QTimer.singleShot(0, self.sync_minimum_height)

    def sync_minimum_height(self):
        minimum_height = self.minimumSizeHint().height()
        if self.minimumHeight() != minimum_height:
            self.setMinimumHeight(minimum_height)
