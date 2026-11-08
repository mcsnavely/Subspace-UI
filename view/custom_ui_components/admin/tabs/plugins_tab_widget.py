from PyQt5 import QtWidgets, QtCore
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout, QtCore
from PyQt5.QtCore import pyqtSlot
from PyQt5.QtWidgets import QTableWidgetItem
from view.custom_ui_components.custom_ui_controls.compact_layout import compact_layout

from view.dialog.add_plugin_dialog import AddPluginDialog
from view.custom_ui_components.admin.plugin_installer import PluginInstaller


class PluginsTab(QtWidgets.QWidget):

    def __init__(self, tab_widget, admin_controller):
        super().__init__()
        self.__controller = admin_controller
        self.is_accepting_user_input = False
        self.setObjectName("plugins_tab")

        self.add_plugin_dialog = AddPluginDialog()
        self.add_plugin_dialog.add_plugin_ok.connect(self.add_plugin_ok)

        plugins_table_widget = QtWidgets.QTableWidget(self)
        self.plugins_table_widget = plugins_table_widget
        plugins_table_widget.setSortingEnabled(True)
        plugins_table_widget.itemChanged.connect(self.plugin_cell_modified)
        plugins_table_widget.itemSelectionChanged.connect(self.plugin_item_selection_change)
        plugins_table_widget.setObjectName("plugins_table_widget")
        plugins_table_widget.setColumnCount(5)
        plugins_table_widget.setHorizontalHeaderLabels(["Id", "Name", "Version", "Key", "Description"])
        plugins_table_widget.setRowCount(0)

        plugin_add_button = QtWidgets.QPushButton(self)
        self.plugin_add_button = plugin_add_button
        plugin_add_button.setObjectName("plugin_add_button")
        plugin_add_button.setText("Add")
        plugin_add_button.clicked.connect(self.add_plugin)

        plugin_delete_button = QtWidgets.QPushButton(self)
        self.plugin_delete_button = plugin_delete_button
        plugin_delete_button.setObjectName("plugin_delete_button")
        plugin_delete_button.setText("Delete")
        plugin_delete_button.setEnabled(False)
        plugin_delete_button.clicked.connect(self.delete_plugin)

        layout = QtWidgets.QVBoxLayout(self)
        layout.addWidget(plugins_table_widget, 1)
        buttons = ButtonFlowLayout()
        buttons.addWidget(plugin_add_button)
        buttons.addWidget(plugin_delete_button)
        layout.addLayout(buttons)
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
                self.plugins_table_widget.item(i, 0).setFlags(QtCore.Qt.ItemIsEnabled)
                self.plugins_table_widget.setItem(i, 1, QTableWidgetItem(plugin.name))
                self.plugins_table_widget.setItem(i, 2, QTableWidgetItem(plugin.version))
                self.plugins_table_widget.setItem(i, 3, QTableWidgetItem(plugin.key))
                self.plugins_table_widget.setItem(i, 4, QTableWidgetItem(plugin.description))
                self.plugins_table_widget.setRowHeight(i, 10)
                i += 1

        self.plugins_table_widget.resizeColumnsToContents()
        self.is_accepting_user_input = True

    @pyqtSlot()
    def add_plugin(self):
        self.add_plugin_dialog.show()

    @pyqtSlot()
    def add_plugin_ok(self):
        self.is_accepting_user_input = False
        name = self.add_plugin_dialog.name_input.text()
        version = self.add_plugin_dialog.version_input.text()
        key = self.add_plugin_dialog.key_input.text()
        description = self.add_plugin_dialog.description_input.text()
        self.__controller.add_plugin(name, version, key, description)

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

    @pyqtSlot()
    def plugin_item_selection_change(self):
        selected = self.plugins_table_widget.selectedItems()
        self.plugin_delete_button.setEnabled(
            len(selected) == 1 and self.plugins_table_widget.item(selected[0].row(), 3).text() not in self.managed_keys)

    def installed_modules_changed(self, descriptors):
        self.managed_keys = {item["server"]["component"] for item in descriptors}
        self.plugin_item_selection_change()

    @pyqtSlot()
    def delete_plugin(self):
        self.is_accepting_user_input = False
        self.__controller.delete_plugin(
            self.plugins_table_widget.item(self.plugins_table_widget.selectedItems()[0].row(), 1).text())
