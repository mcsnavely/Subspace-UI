from PyQt5 import QtWidgets, QtCore
from PyQt5.QtCore import pyqtSlot
from PyQt5.QtWidgets import QTableWidgetItem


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
        plugins_table_widget.itemSelectionChanged.connect(self.plugin_item_selection_change)
        plugins_table_widget.setGeometry(QtCore.QRect(15, 31, 921, 651))
        plugins_table_widget.setObjectName("plugins_table_widget")
        plugins_table_widget.setColumnCount(5)
        plugins_table_widget.setHorizontalHeaderLabels(["Id", "Name", "Version", "Key", "Description"])
        plugins_table_widget.setRowCount(0)

        plugin_add_button = QtWidgets.QPushButton(self)
        self.plugin_add_button = plugin_add_button
        plugin_add_button.setGeometry(QtCore.QRect(10, 700, 81, 26))
        plugin_add_button.setObjectName("plugin_add_button")
        plugin_add_button.setText("Add")
        plugin_add_button.clicked.connect(self.add_plugin)

        plugin_delete_button = QtWidgets.QPushButton(self)
        self.plugin_delete_button = plugin_delete_button
        plugin_delete_button.setGeometry(QtCore.QRect(97, 700, 81, 26))
        plugin_delete_button.setObjectName("plugin_delete_button")
        plugin_delete_button.setText("Delete")
        plugin_delete_button.setEnabled(False)
        plugin_delete_button.clicked.connect(self.delete_plugin)

        tab_widget.addTab(self, "Plug-ins")

        self.__controller.plugins_model.plugin_model_changed.connect(self.plugins_change)
        self.__controller.get_plugins()

    @pyqtSlot()
    def plugins_change(self):
        new_plugins = self.__controller.plugins_model.contents
        self.is_accepting_user_input = False
        if new_plugins is not None:
            self.plugins_table_widget.setRowCount(len(new_plugins))
            i = 0
            for id, plugin in new_plugins.items():
                self.plugins_table_widget.setItem(i, 0, QTableWidgetItem(str(plugin.Id)))
                self.plugins_table_widget.item(i, 0).setFlags(QtCore.Qt.ItemIsEnabled)
                self.plugins_table_widget.setItem(i, 1, QTableWidgetItem(plugin.Name))
                self.plugins_table_widget.setItem(i, 2, QTableWidgetItem(plugin.Version))
                self.plugins_table_widget.setItem(i, 3, QTableWidgetItem(plugin.Key))
                self.plugins_table_widget.setItem(i, 4, QTableWidgetItem(plugin.Description))
                self.plugins_table_widget.setRowHeight(i, 10)
                i += 1

        self.plugins_table_widget.resizeColumnsToContents()
        self.is_accepting_user_input = True

    def add_plugin(self):
        name, name_done = QtWidgets.QInputDialog.getText(self, 'Add Plugin Name', 'Name:')
        version, version_done = QtWidgets.QInputDialog.getText(self, 'Add Plugin Version', 'Version:')
        key, key_done = QtWidgets.QInputDialog.getText(self, 'Add Plugin Key', 'Key:')
        description, description_done = QtWidgets.QInputDialog.getText(self, 'Add Plugin Description', 'Description:')

        if name_done and version_done and key_done and description_done and name != "" and version != "" \
                and key != "" and description != "":
            self.__controller.add_plugin(name, version, key, description)

    def plugin_cell_modified(self, item):
        if self.is_accepting_user_input:
            self.__controller.update_plugin(
                self.plugins_table_widget.item(item.row(), 0).text(),
                self.plugins_table_widget.item(item.row(), 1).text(),
                self.plugins_table_widget.item(item.row(), 2).text(),
                self.plugins_table_widget.item(item.row(), 3).text(),
                self.plugins_table_widget.item(item.row(), 4).text())

    def plugin_item_selection_change(self):
        self.plugin_delete_button.setEnabled(len(self.plugins_table_widget.selectedItems()) == 1)

    def delete_plugin(self):
        self.__controller.delete_plugin(
            self.plugins_table_widget.item(self.plugins_table_widget.selectedItems()[0].row(), 1).text())
