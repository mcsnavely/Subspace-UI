from PyQt5 import QtWidgets, QtCore
from PyQt5.QtCore import pyqtSlot
from PyQt5.QtWidgets import QVBoxLayout, QHBoxLayout, QListWidget

from controller.access_request_controller import AccessRequestController
from controller.client_controller import ClientController
from controller.data_transfer_objects.remote_system_dto import SystemBuilder
from controller.messaging_controller import MessagingController
from controller.notification_controller import NotificationController
from controller.services.session.session_factory import SessionFactory
from controller.welcome_controller import WelcomeController
from model.remote_systems_model import RemoteSystemsModel
from view.custom_ui_components.custom_ui_controls.custom_buttons import create_button
from view.custom_ui_components.remote_client.remote_client_content_container import SystemBrowserTab, SearchTab
from view.dialog.add_system_dialog import AddSystemDialog
from view.dialog.update_system_dialog import UpdateSystemDialog


class RemoteClientWindow(QtWidgets.QWidget):
    def __init__(self, client_controller: ClientController, notification_controller: NotificationController,
                 access_request_controller: AccessRequestController, welcome_controller: WelcomeController,
                 messaging_controller: MessagingController):
        super().__init__()
        self.__systems_model = RemoteSystemsModel()
        self.__controller = client_controller
        self.__notif_controller = notification_controller
        self.__access_request_controller = access_request_controller
        self.__remote_system_to_session_id_map = dict()
        self.__welcome_controller = welcome_controller
        self.__messaging_controller = messaging_controller

        self.setMinimumSize(1390, 1000)
        self.setMaximumSize(1390, 1000)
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

        self.connect_button = create_button(self, "Connect", True)
        dash_sidebar_layout.addWidget(self.connect_button)
        self.connect_button.clicked.connect(self.connect_button_clicked)

        self.add_system_button = create_button(self, "Add System", True)
        dash_sidebar_layout.addWidget(self.add_system_button)
        self.add_system_button.clicked.connect(self.add_system_button_clicked)

        self.delete_system_button = create_button(self, "Delete System", True)
        dash_sidebar_layout.addWidget(self.delete_system_button)
        self.delete_system_button.clicked.connect(self.delete_system_button_clicked)

        self.update_system_button = create_button(self, "Edit System", True)
        dash_sidebar_layout.addWidget(self.update_system_button)
        self.update_system_button.clicked.connect(self.update_system_button_clicked)

        self.enable_system_related_buttons(False)

        self.tab_widget = QtWidgets.QTabWidget()
        self.tab_widget.setGeometry(QtCore.QRect(10, 20, 971, 1071))
        self.tab_widget.setLayoutDirection(QtCore.Qt.LeftToRight)
        self.tab_widget.setTabPosition(QtWidgets.QTabWidget.South)
        self.tab_widget.setTabShape(QtWidgets.QTabWidget.Rounded)
        self.tab_widget.setObjectName("tab_widget")

        SearchTab(self.tab_widget, self.__controller)
        self.system_browser = SystemBrowserTab(self.tab_widget, self.__controller, self.__notif_controller,
                                               self.__access_request_controller, self.__welcome_controller,
                                               self.__messaging_controller)

        self.tab_widget.setCurrentIndex(0)
        side_layout.addWidget(self.tab_widget)

        self.__controller.remote_systems_model.remote_systems_model_changed.connect(self.remote_systems_change)
        self.get_remote_systems()

        self.systems_list.currentItemChanged.connect(self.systems_selection_changed)

    def _create_update_dialog(self, system_to_update):
        self.update_system_dialog = UpdateSystemDialog(system_to_update)
        self.update_system_dialog.update_system_ok.connect(self.update_system_ok)

    def get_remote_systems(self):
        self.__controller.get_all_remote_systems()

    def get_current_system_id(self) -> str:
        if self.systems_list.currentItem() is None:
            return ""
        parsed_components = self.systems_list.currentItem().text().split(": ")
        return parsed_components[0]

    @pyqtSlot()
    def connect_button_clicked(self):
        if self.systems_list.currentItem() is None:
            return

        system_id = self.get_current_system_id()
        system = self.__systems_model[system_id]

        user_id = system.userId
        user_name = system.userName
        password = system.password
        ip_and_port = system.ipAddress.split(":")

        # create an active remote session...
        session_id = self.__controller.connect_to_remote(ip_and_port[0], ip_and_port[1], user_id, user_name, password)
        self.__remote_system_to_session_id_map[system_id] = session_id
        session = SessionFactory.instance().get_session(session_id)
        session.remote_system_connected.connect(lambda: self.new_remote_connected(system.systemName, session_id))

    @pyqtSlot()
    def new_remote_connected(self, name, session_id):
        system_id = next((sid for sid, sess_id in self.__remote_system_to_session_id_map.items()
                          if sess_id == session_id), None)
        system = self.__systems_model.get(system_id) if system_id is not None else None
        self.system_browser.add_new_connection(name, session_id, system)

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
        new_system = SystemBuilder().with_name(name).with_ip_address(ip).with_user_id(userId).with_user_name(
            userName).with_password(password).build()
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
            updated_system.systemName = self.update_system_dialog.name_input.text()
            updated_system.ipAddress = self.update_system_dialog.ip_input.text()
            updated_system.userId = self.update_system_dialog.user_id_input.text()
            updated_system.userName = self.update_system_dialog.user_name_input.text()
            updated_system.password = self.update_system_dialog.password_input.text()
            self.__controller.update_remote_system(updated_system)

    @pyqtSlot()
    def remote_systems_change(self):
        self.systems_list.clear()
        self.__systems_model = self.__controller.remote_systems_model.contents
        if self.__systems_model is None:
            return

        for system_id in self.__systems_model:
            system = self.__systems_model[system_id]
            self.systems_list.addItem(system_id + ": " + system.systemName)

        # Do not auto-select a row; action buttons should remain disabled until explicit selection.
        self.systems_list.clearSelection()
        self.enable_system_related_buttons(False)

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
