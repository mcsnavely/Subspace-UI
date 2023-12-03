from PyQt5 import QtWidgets, QtCore
from PyQt5.QtCore import pyqtSlot
from PyQt5.QtWidgets import QHBoxLayout, QVBoxLayout, QListWidget, QListWidgetItem

from controller.data_transfer_objects.remote_system_dto import SystemBuilder
from model.remote_systems_model import RemoteSystemsModel
from view.dialog.add_system_dialog import AddSystemDialog
from view.dialog.update_system_dialog import UpdateSystemDialog


# TODO:
# Connect button is not ready to be function yet.  When connected, consider a dashboard view approach to the UI.
# What IS ready is the Search.  When clicked, brings up search query.  Results displayed in tab.  Add button to update
# results.  Add indicator when all received or time is up.  I now have the get available services request, response, and
# model ready.

class SearchResultListItem(QListWidgetItem):
    def __init__(self, responding_system_ip, responding_system_name, matching_ip):
        super().__init__()

        self.__responding_system_ip = "Responding System UNKNOWN"
        if len(responding_system_ip) > 0:
            self.__responding_system_ip = responding_system_ip

        self.__responding_system_name = "Responding System Name UNKNOWN"
        if len(responding_system_name) > 0:
            self.__responding_system_name = responding_system_name

        self.__matching_ip = "UNKNOWN MATCH"
        if len(matching_ip) > 0:
            self.__matching_ip = matching_ip

        self.setForeground(QtCore.Qt.yellow)
        self.setText("[ {0} ]  [ {1} ]  [ {2} ]".format(self.__responding_system_ip, self.responding_system_name, self.__matching_ip))

    def __eq__(self, other):
        if not isinstance(other, SearchResultListItem):
            return NotImplemented

        return self.__matching_ip == other.matching_ip

    @property
    def responding_system_ip(self) -> str:
        return self.__responding_system_ip

    @property
    def responding_system_name(self) -> str:
        return self.__responding_system_name

    @property
    def matching_ip(self) -> str:
        return self.__matching_ip


class AutoClearingLineInput(QtWidgets.QLineEdit):
    def __init__(self, parent=None, initial_text=None):
        super().__init__(parent)
        self.__initial_text = initial_text
        self.setText(self.__initial_text)

    def focusInEvent(self, event) -> None:
        if self.text() == self.__initial_text:
            self.clear()
        super().focusInEvent(event)

    def focusOutEvent(self, event) -> None:
        if len(self.text()) < 1:
            self.setText(self.__initial_text)
        super().focusOutEvent(event)


class SystemBrowserTab(QtWidgets.QWidget):

    def __init__(self, tab_widget):
        super().__init__()
        self.setObjectName("system_browser_tab")

        tab_widget.addTab(self, "System Browser")


class SearchTab(QtWidgets.QWidget):

    def __init__(self, tab_widget, client_controller):
        super().__init__()
        self.setObjectName("search_tab")
        self.__client_controller = client_controller

        tab_widget.addTab(self, "User System Search")

        layout = QVBoxLayout()
        self.setLayout(layout)

        search_input_layout = QHBoxLayout()
        layout.addLayout(search_input_layout)

        results_layout = QHBoxLayout()
        layout.addLayout(results_layout)

        button_layout = QHBoxLayout()
        layout.addLayout(button_layout)

        search_input = AutoClearingLineInput(initial_text="Search For")
        self.search_input = search_input
        search_input.setMaxLength(128)
        search_input.setMinimumSize(500, 40)
        search_input_layout.addWidget(search_input)
        search_input.textChanged.connect(self.search_text_changed)

        results_list = QListWidget()
        self.results_list = results_list
        results_list.setMinimumSize(500, 300)
        results_layout.addWidget(results_list)

        self.search_button = RemoteClientWindow.create_button(self, "Search", False)
        button_layout.addWidget(self.search_button)
        self.search_button.clicked.connect(self.search_button_clicked)

        self.update_search_button = RemoteClientWindow.create_button(self, "Update Search Results", False)
        button_layout.addWidget(self.update_search_button)
        self.update_search_button.clicked.connect(self.update_search_button_clicked)

        self.__client_controller.search_model.search_model_changed.connect(self.search_results_change)

    def search_text_changed(self):
        if len(self.search_input.text()) > 0 and self.search_input.text() != "Enter Search String":
            self.search_button.setEnabled(True)
            self.update_search_button.setEnabled(True)
        else:
            self.search_button.setEnabled(False)
            self.update_search_button.setEnabled(False)

    @pyqtSlot()
    def search_button_clicked(self):
        if len(self.search_input.text()) > 0:
            self.results_list.clear()
            self.search_button.setEnabled(False)
            self.__client_controller.send_search_request(self.search_input.text())

    @pyqtSlot()
    def update_search_button_clicked(self):
        self.__client_controller.update_search_results()

    @pyqtSlot()
    def search_results_change(self):
        if self.__client_controller.search_model.is_final_result_set:
            self.search_button.setEnabled(True)

        model = self.__client_controller.search_model.contents
        for i in range(0, len(model)):
            for j in range(0, len(model[i]["MatchingIps"])):
                new_item = SearchResultListItem(model[i]["RespondingIpAddress"], model[i]["RespondingSystemName"], model[i]["MatchingIps"][j])
                items = [self.results_list.item(x) for x in range(self.results_list.count())]
                if new_item not in items:
                    self.results_list.addItem(new_item)


class RemoteClientWindow(QtWidgets.QWidget):
    def __init__(self, client_controller):
        super().__init__()
        self.__systems_model = RemoteSystemsModel()
        self.__controller = client_controller
        self.__remote_sysstem_to_session_id_map = dict()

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

        self.connect_button = self.create_button(self, "Connect", True)
        dash_sidebar_layout.addWidget(self.connect_button)
        self.connect_button.clicked.connect(self.connect_button_clicked)

        self.add_system_button = self.create_button(self, "Add System", True)
        dash_sidebar_layout.addWidget(self.add_system_button)
        self.add_system_button.clicked.connect(self.add_system_button_clicked)

        self.delete_system_button = self.create_button(self, "Delete System", True)
        dash_sidebar_layout.addWidget(self.delete_system_button)
        self.delete_system_button.clicked.connect(self.delete_system_button_clicked)

        self.update_system_button = self.create_button(self, "Edit System", True)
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
        SearchTab(self.tab_widget, self.__controller)

        self.tab_widget.setCurrentIndex(0)
        side_layout.addWidget(self.tab_widget)

        self.__controller.remote_systems_model.remote_systems_model_changed.connect(self.remote_systems_change)
        self.get_remote_systems()

        self.systems_list.currentItemChanged.connect(self.systems_selection_changed)

    @staticmethod
    def create_button(parent, text, enabled) -> QtWidgets.QPushButton:
        button = QtWidgets.QPushButton(parent)
        button.setMinimumSize(150, 40)
        button.setText(text)
        button.setEnabled(enabled)
        return button

    def _create_update_dialog(self, system_to_update):
        self.update_system_dialog = UpdateSystemDialog(system_to_update)
        self.update_system_dialog.update_system_ok.connect(self.update_system_ok)

    def get_remote_systems(self):
        self.__controller.get_all_remote_systems()





    # TODO:  finish connect method vv

    def get_current_session_id(self) -> str:
        if self.systems_list.currentItem() is None:
            return ""
        parsed_components = self.systems_list.currentItem().text().split(": ")
        return parsed_components[0]

    @pyqtSlot()
    def connect_button_clicked(self):
        if self.systems_list.currentItem() is None:
            return

        parsed_components = self.systems_list.currentItem().text().split(": ")
        string_id = parsed_components[0]
        system = self.__systems_model[string_id]

        user_id = system.UserId
        user_name = system.UserName
        password = system.Password
        ip_and_port = system.IpAddress.split(":")

        # create an active remote session...
        session_id = self.__controller.connect_to_remote(ip_and_port[0], ip_and_port[1], user_id, user_name, password)
        self.__remote_sysstem_to_session_id_map[string_id] = session_id
        print(f"New Session with id {session_id} added to the remote system to session map")

        # retrieve the services provided to the user by the remote system...
        self.__controller.get_available_services(session_id, user_id)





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
