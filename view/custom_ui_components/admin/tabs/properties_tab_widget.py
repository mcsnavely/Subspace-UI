# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtWidgets, QtCore
from PyQt6.QtCore import pyqtSlot
from PyQt6.QtWidgets import QTableWidgetItem

from view.dialog.add_property_dialog import AddPropertyDialog
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout
from view.custom_ui_components.custom_ui_controls.compact_layout import compact_layout


class PropertiesTab(QtWidgets.QWidget):

    def __init__(self, tab_widget, admin_controller):
        super().__init__()
        self.__controller = admin_controller
        self.is_accepting_user_input = False
        self.setObjectName("properties_tab")

        self.add_property_dialog = AddPropertyDialog()
        self.add_property_dialog.add_property_ok.connect(self.add_property_ok)

        table_widget = QtWidgets.QTableWidget(self)
        self.table_widget = table_widget
        table_widget.setProperty("showDropIndicator", False)
        table_widget.setDragDropOverwriteMode(False)
        table_widget.setColumnCount(3)
        table_widget.setHorizontalHeaderLabels(["Id", "Name", "Value"])
        table_widget.setObjectName("tableWidget")
        table_widget.setRowCount(0)
        table_widget.itemChanged.connect(self.property_cell_modified)
        table_widget.itemSelectionChanged.connect(self.property_item_selection_change)
        table_widget.setWordWrap(True)
        table_widget.setSortingEnabled(True)

        horizontal_layout_widget = QtWidgets.QWidget(self)
        horizontal_layout_widget.setObjectName("horizontalLayoutWidget")

        horizontal_layout = ButtonFlowLayout(horizontal_layout_widget)
        horizontal_layout.setContentsMargins(0, 0, 0, 0)
        horizontal_layout.setObjectName("horizontalLayout")

        add_button = QtWidgets.QPushButton(horizontal_layout_widget)
        self.add_button = add_button
        add_button.setObjectName("add_button")
        add_button.setText("Add")
        add_button.clicked.connect(self.add_property)
        horizontal_layout.addWidget(add_button)

        delete_button = QtWidgets.QPushButton(horizontal_layout_widget)
        self.delete_button = delete_button
        delete_button.setObjectName("delete_button")
        delete_button.setText("Delete")
        delete_button.clicked.connect(self.delete_property)
        delete_button.setEnabled(False)
        horizontal_layout.addWidget(delete_button)

        layout = QtWidgets.QVBoxLayout(self)
        layout.addWidget(table_widget, 1)
        layout.addWidget(horizontal_layout_widget)
        table_widget.horizontalHeader().setStretchLastSection(True)

        tab_widget.addTab(self, "Properties")
        compact_layout(self)

        self.__controller.properties_model.properties_model_changed.connect(self.properties_change)
        self.get_properties()

    @staticmethod
    def populate_id_in_table_row(table_widget, received_properties, row):
        table_widget.setItem(row, 0, QTableWidgetItem(str(received_properties[row]["id"])))
        table_widget.item(row, 0).setFlags(QtCore.Qt.ItemFlag.ItemIsEnabled)
        table_widget.setItem(row, 1, QTableWidgetItem(received_properties[row]["name"]))

    def get_properties(self):
        self.is_accepting_user_input = False
        self.__controller.get_properties()

    @pyqtSlot()
    def properties_change(self):
        self.is_accepting_user_input = False
        received_properties = self.__controller.properties_model.contents
        if received_properties is not None:
            self.table_widget.setRowCount(len(received_properties))
            for i in range(len(received_properties)):
                PropertiesTab.populate_id_in_table_row(self.table_widget, received_properties, i)
                self.table_widget.item(i, 1).setFlags(QtCore.Qt.ItemFlag.ItemIsEnabled)
                self.table_widget.setItem(i, 2, QTableWidgetItem(received_properties[i]["value"]))
                self.table_widget.setRowHeight(i, 10)

        self.table_widget.resizeColumnsToContents()
        self.is_accepting_user_input = True

    @pyqtSlot()
    def add_property(self):
        self.add_property_dialog.show()

    @pyqtSlot()
    def add_property_ok(self):
        self.is_accepting_user_input = False
        name = self.add_property_dialog.name_input.text()
        value = self.add_property_dialog.value_input.text()
        self.__controller.add_property(name, value)

    @pyqtSlot()
    def delete_property(self):
        self.is_accepting_user_input = False
        self.__controller.delete_property(self.table_widget.item(self.table_widget.selectedItems()[0].row(), 1).text())

    def property_cell_modified(self, item):
        if self.is_accepting_user_input and item.column() == 2:
            self.is_accepting_user_input = False
            self.__controller.update_property(
                self.table_widget.item(item.row(), 0).text(),
                self.table_widget.item(item.row(), 1).text(),
                item.text())

    @pyqtSlot()
    def property_item_selection_change(self):
        self.delete_button.setEnabled(len(self.table_widget.selectedItems()) == 1)
