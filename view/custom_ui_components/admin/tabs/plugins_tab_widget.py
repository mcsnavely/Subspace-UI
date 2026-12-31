# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtWidgets, QtCore
from PyQt6.QtCore import pyqtSlot
from PyQt6.QtWidgets import QTableWidgetItem
from view.custom_ui_components.custom_ui_controls.compact_layout import compact_layout

from view.custom_ui_components.admin.plugin_installer import PluginInstaller


class PluginsTab(QtWidgets.QWidget):

    def __init__(self, tab_widget, admin_controller):
        super().__init__()
        self.__controller = admin_controller
        self.is_accepting_user_input = False
        self.setObjectName("plugins_tab")

        plugins_table_widget = QtWidgets.QTableWidget(self)
        self.plugins_table_widget = plugins_table_widget
        plugins_table_widget.setSortingEnabled(True)
        plugins_table_widget.itemChanged.connect(self.plugin_cell_modified)
        plugins_table_widget.setObjectName("plugins_table_widget")
        plugins_table_widget.setColumnCount(5)
        plugins_table_widget.setHorizontalHeaderLabels(["Id", "Name", "Version", "Key", "Description"])
        plugins_table_widget.setRowCount(0)

        layout = QtWidgets.QVBoxLayout(self)
        layout.addWidget(plugins_table_widget, 1)
        self.installer = PluginInstaller(admin_controller, self)
        self.installer.registry_changed.connect(self.installed_modules_changed)
        self.managed_keys = set()
        layout.addWidget(self.installer)
        plugins_table_widget.horizontalHeader().setStretchLastSection(True)

        tab_widget.addTab(self, "Plug-ins")
        compact_layout(self)

        self.__controller.plugins_model.plugin_model_changed.connect(self.plugins_change)
        self.__controller.get_plugins()

    @pyqtSlot()
    def plugins_change(self):
        self.is_accepting_user_input = False
        new_plugins = self.__controller.plugins_model.contents
        if new_plugins is not None:
            self.plugins_table_widget.setRowCount(len(new_plugins))
            i = 0
            for id, plugin in new_plugins.items():
                self.plugins_table_widget.setItem(i, 0, QTableWidgetItem(str(plugin.id)))
                self.plugins_table_widget.item(i, 0).setFlags(QtCore.Qt.ItemFlag.ItemIsEnabled)
                self.plugins_table_widget.setItem(i, 1, QTableWidgetItem(plugin.name))
                self.plugins_table_widget.setItem(i, 2, QTableWidgetItem(plugin.version))
                self.plugins_table_widget.setItem(i, 3, QTableWidgetItem(plugin.key))
                self.plugins_table_widget.setItem(i, 4, QTableWidgetItem(plugin.description))
                self.plugins_table_widget.setRowHeight(i, 10)
                i += 1

        self.plugins_table_widget.resizeColumnsToContents()
        self.is_accepting_user_input = True

    def plugin_cell_modified(self, item):
        if self.is_accepting_user_input:
            if self.plugins_table_widget.item(item.row(), 3).text() in self.managed_keys:
                self.installer.failed("Installed module metadata is managed by its installer.")
                self.plugins_change()
                return

            self.is_accepting_user_input = False
            self.__controller.update_plugin(
                self.plugins_table_widget.item(item.row(), 0).text(),
                self.plugins_table_widget.item(item.row(), 1).text(),
                self.plugins_table_widget.item(item.row(), 2).text(),
                self.plugins_table_widget.item(item.row(), 3).text(),
                self.plugins_table_widget.item(item.row(), 4).text())

    def installed_modules_changed(self, descriptors):
        self.managed_keys = {item["server"]["component"] for item in descriptors}
