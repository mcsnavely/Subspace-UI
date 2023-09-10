from PyQt5 import QtWidgets, QtCore
from PyQt5.QtCore import pyqtSlot
from PyQt5.QtWidgets import QHBoxLayout, QVBoxLayout, QPlainTextEdit, QListWidget

from controller.data_transfer_objects.remote_system_dto import SystemBuilder
from model.remote_systems_model import RemoteSystemsModel
from view.dialog.add_system_dialog import AddSystemDialog
from view.dialog.update_system_dialog import UpdateSystemDialog


class SystemBrowserTab(QtWidgets.QWidget):

    def __init__(self, tab_widget):
        super().__init__()
        self.setObjectName("system_browser_tab")

        tab_widget.addTab(self, "System Browser")


class SearchTab(QtWidgets.QWidget):

    def __init__(self, tab_widget):
        super().__init__()
        self.setObjectName("search_tab")

        tab_widget.addTab(self, "User System Search")


class RemoteClientWindow(QtWidgets.QWidget):
    def __init__(self, client_controller):
        super().__init__()
        self.__systems_model = RemoteSystemsModel()
        self.__controller = client_controller

        self.setMinimumSize(1390, 800)
        self.setMaximumSize(1390, 800)
        self.setWindowTitle("Remote Client")

        self.add_system_dialog = AddSystemDialog()
        self.add_system_dialog.add_system_ok.connect(self.add_system_ok)

        self.update_system_dialog = None

        dash_layout = QHBoxLayout()
        self.setLayout(dash_layout)
        dash_sidebar_layout = QVBoxLayout()
        dash_layout.addLayout(dash_sidebar_layout)
        side_layout = QVBoxLayout()
        dash_layout.addLayout(side_layout)

        self.systems_list = QListWidget()
        self.systems_list.setMinimumSize(100, 50)
        self.systems_list.setMaximumSize(200, 800)
        dash_sidebar_layout.addWidget(self.systems_list)

        self.connect_button = self._create_button("Connect", True)
        dash_sidebar_layout.addWidget(self.connect_button)
        # export_button.clicked.connect(self.connect_button_clicked)

        self.search_button = self._create_button("Search", True)
        dash_sidebar_layout.addWidget(self.search_button)
        # export_button.clicked.connect(self.search_button_clicked)

        self.add_system_button = self._create_button("Add System", True)
        dash_sidebar_layout.addWidget(self.add_system_button)
        self.add_system_button.clicked.connect(self.add_system_button_clicked)

        self.delete_system_button = self._create_button("Delete System", True)
        dash_sidebar_layout.addWidget(self.delete_system_button)
        self.delete_system_button.clicked.connect(self.delete_system_button_clicked)

        self.update_system_button = self._create_button("Edit System", True)
        dash_sidebar_layout.addWidget(self.update_system_button)
        self.update_system_button.clicked.connect(self.update_system_button_clicked)

        self.enable_system_related_buttons(False)

        self.tab_widget = QtWidgets.QTabWidget()
        self.tab_widget.setGeometry(QtCore.QRect(10, 20, 971, 1071))
        self.tab_widget.setLayoutDirection(QtCore.Qt.LeftToRight)
        self.tab_widget.setTabPosition(QtWidgets.QTabWidget.South)
        self.tab_widget.setTabShape(QtWidgets.QTabWidget.Rounded)
        self.tab_widget.setObjectName("tab_widget")

        SystemBrowserTab(self.tab_widget)
        SearchTab(self.tab_widget)

        self.tab_widget.setCurrentIndex(0)
        side_layout.addWidget(self.tab_widget)

        self.__controller.remote_systems_model.remote_systems_model_changed.connect(self.remote_systems_change)
        self.get_remote_systems()

        self.systems_list.currentItemChanged.connect(self.systems_selection_changed)

    def _create_button(self, text, enabled) -> QtWidgets.QPushButton:
        button = QtWidgets.QPushButton(self)
        button.setMinimumSize(150, 40)
        button.setText(text)
        button.setEnabled(enabled)
        return button

    def _create_update_dialog(self, system_to_update):
        self.update_system_dialog = UpdateSystemDialog(system_to_update)
        self.update_system_dialog.update_system_ok.connect(self.update_system_ok)

    def get_remote_systems(self):
        self.__controller.get_all_remote_systems()

    @pyqtSlot()
    def add_system_button_clicked(self):
        self.add_system_dialog.show()

    @pyqtSlot()
    def add_system_ok(self):
        # self.is_accepting_user_input = False
        name = self.add_system_dialog.name_input.text()
        ip = self.add_system_dialog.ip_input.text()
        userId = self.add_system_dialog.user_id_input.text()
        userName = self.add_system_dialog.user_name_input.text()
        password = self.add_system_dialog.password_input.text()
        new_system = SystemBuilder().with_name(name).with_ip_address(ip).with_user_id(userId).with_user_name(userName).with_password(password).build()
        self.__controller.add_remote_system(new_system)

    @pyqtSlot()
    def update_system_button_clicked(self):
        parsed_components = self.systems_list.currentItem().text().split(": ")
        string_id = parsed_components[0]
        updated_system = self.__systems_model[string_id]

        if updated_system is not None:
            self._create_update_dialog(updated_system)
            self.update_system_dialog.show()

    @pyqtSlot()
    def update_system_ok(self):
        # self.is_accepting_user_input = False
        parsed_components = self.systems_list.currentItem().text().split(": ")
        string_id = parsed_components[0]
        updated_system = self.__systems_model[string_id]

        if updated_system is not None:
            updated_system.SystemName = self.update_system_dialog.name_input.text()
            updated_system.IpAddress = self.update_system_dialog.ip_input.text()
            updated_system.UserId = self.update_system_dialog.user_id_input.text()
            updated_system.UserName = self.update_system_dialog.user_name_input.text()
            updated_system.Password = self.update_system_dialog.password_input.text()
            self.__controller.update_remote_system(updated_system)

    @pyqtSlot()
    def remote_systems_change(self):
        print("\n--== PROCESSING REMOTE SYSTEMS CHANGE ==--\n")
        self.systems_list.clear()
        self.__systems_model = self.__controller.remote_systems_model.contents
        if self.__systems_model is None:
            return

        for system_id in self.__systems_model:
            system = self.__systems_model[system_id]
            self.systems_list.addItem(system_id + ": " + system.SystemName)

    def systems_selection_changed(self):
        if self.systems_list.currentItem() is not None:
            self.enable_system_related_buttons(True)
        else:
            self.enable_system_related_buttons(False)

    @pyqtSlot()
    def delete_system_button_clicked(self):
        if self.systems_list.currentItem() is None:
            return
        parsed_components = self.systems_list.currentItem().text().split(": ")
        string_id = parsed_components[0]
        _id = int(string_id)
        self.__controller.delete_remote_system(_id)

    def enable_system_related_buttons(self, value):
        self.connect_button.setEnabled(value)
        self.delete_system_button.setEnabled(value)
        self.update_system_button.setEnabled(value)
