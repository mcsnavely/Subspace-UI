from PyQt5 import QtWidgets, QtCore
from PyQt5.QtWidgets import QTableWidgetItem


def populate_id_in_table_row(table_widget, payload, row):
    table_widget.setItem(row, 0, QTableWidgetItem(str(payload["Properties"][row]["Id"])))
    table_widget.item(row, 0).setFlags(QtCore.Qt.ItemIsEnabled)
    table_widget.setItem(row, 1, QTableWidgetItem(payload["Properties"][row]["Name"]))


class PropertiesTab(QtWidgets.QWidget):

    def __init__(self, tab_widget, service):
        super().__init__()
        self.service = service
        self.is_accepting_user_input = False
        self.setObjectName("properties_tab")

        table_widget = QtWidgets.QTableWidget(self)
        self.table_widget = table_widget
        table_widget.setGeometry(QtCore.QRect(10, 30, 941, 911))
        table_widget.setSizeAdjustPolicy(QtWidgets.QAbstractScrollArea.AdjustToContents)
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
        horizontal_layout_widget.setGeometry(QtCore.QRect(10, 960, 321, 61))
        horizontal_layout_widget.setObjectName("horizontalLayoutWidget")

        horizontal_layout = QtWidgets.QHBoxLayout(horizontal_layout_widget)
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

        tab_widget.addTab(self, "Properties")
        self.get_properties()

    def get_properties(self):
        self.is_accepting_user_input = False
        payload = self.service.read_properties_by_group("properties")
        if payload["Properties"] is not None:
            self.table_widget.setRowCount(len(payload["Properties"]))
            for i in range(len(payload["Properties"])):
                populate_id_in_table_row(self.table_widget, payload, i)
                self.table_widget.item(i, 1).setFlags(QtCore.Qt.ItemIsEnabled)
                self.table_widget.setItem(i, 2, QTableWidgetItem(payload["Properties"][i]["Value"]))
                self.table_widget.setRowHeight(i, 10)

        self.table_widget.resizeColumnsToContents()
        self.is_accepting_user_input = True

    def add_property(self):
        name, name_done = QtWidgets.QInputDialog.getText(self, 'Add Property Name', 'Property Name:')
        value, value_done = QtWidgets.QInputDialog.getText(self, 'Add Property Value', 'Property Value:')
        if name_done and value_done and name != "" and value != "":
            self.service.send_add_property(name, value)
            self.get_properties()

    def delete_property(self):
        self.service.send_delete_property(self.table_widget.item(self.table_widget.selectedItems()[0].row(), 1).text())
        self.get_properties()

    def property_cell_modified(self, item):
        if self.is_accepting_user_input and item.column() == 2:
            self.service.send_update_property(
                self.table_widget.item(item.row(), 0).text(),
                self.table_widget.item(item.row(), 1).text(),
                item.text())
            self.get_properties()

    def property_item_selection_change(self):
        self.delete_button.setEnabled(len(self.table_widget.selectedItems()) == 1)
