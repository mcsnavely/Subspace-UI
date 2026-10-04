from PyQt5 import QtWidgets, QtCore
from PyQt5.QtCore import pyqtSlot
from PyQt5.QtWidgets import QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem

from controller.access_request_controller import AccessRequestController
from controller.client_controller import ClientController
from controller.notification_controller import NotificationController
from controller.messaging_controller import MessagingController
from controller.services.session.session_factory import SessionFactory
from controller.welcome_controller import WelcomeController
from view.custom_ui_components.custom_ui_controls.button_bar import ButtonBar
from view.custom_ui_components.custom_ui_controls.custom_buttons import create_button
from view.custom_ui_components.custom_ui_controls.custom_text_input import AutoClearingLineInput
from view.custom_ui_components.remote_client.views.access_request_view import AccessRequestView
from view.custom_ui_components.remote_client.views.chat_view import ChatView
from view.custom_ui_components.remote_client.views.messaging_view import MessagingView
from view.custom_ui_components.remote_client.views.notification_view import NotificationView
from view.custom_ui_components.remote_client.views.welcome_view import WelcomeView

"""
This component will contain all the remote system controls and sessions.  Each session will get its own tab.
"""

"""
User Search Tab content 
"""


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

        self.search_button = create_button(self, "Search", False)
        button_layout.addWidget(self.search_button)
        self.search_button.clicked.connect(self.search_button_clicked)

        self.update_search_button = create_button(self, "Update Search Results", False)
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
            for j in range(0, len(model[i]["matchingIps"])):
                new_item = SearchResultListItem(model[i]["respondingIpAddress"], model[i]["respondingSystemName"],
                                                model[i]["matchingIps"][j])
                items = [self.results_list.item(x) for x in range(self.results_list.count())]
                if new_item not in items:
                    self.results_list.addItem(new_item)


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
        self.setText("[ {0} ]  [ {1} ]  [ {2} ]".format(self.__responding_system_ip, self.responding_system_name,
                                                        self.__matching_ip))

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


"""
System Browser Tab content 
"""


class SystemBrowserTab(QtWidgets.QWidget):

    def __init__(self, tab_widget, client_controller: ClientController, notification_controller: NotificationController,
                 access_request_controller: AccessRequestController, welcome_controller: WelcomeController,
                 messaging_controller: MessagingController):
        super().__init__()
        self.__controller = client_controller
        self.__notif_controller = notification_controller
        self.__access_request_controller = access_request_controller
        self.__welcome_controller = welcome_controller
        self.__messaging_controller = messaging_controller
        self.setObjectName("system_browser_tab")
        tab_widget.addTab(self, "System Browser")

        self.setLayout(QVBoxLayout())

        self.remote_systems_tab_group = QtWidgets.QTabWidget()
        self.remote_systems_tab_group.setLayoutDirection(QtCore.Qt.LeftToRight)
        self.remote_systems_tab_group.setTabPosition(QtWidgets.QTabWidget.North)
        self.remote_systems_tab_group.setTabShape(QtWidgets.QTabWidget.Rounded)
        self.remote_systems_tab_group.currentChanged.connect(self.tab_changed)
        self.layout().addWidget(self.remote_systems_tab_group)

        self.button_bar = ButtonBar(True, "Disconnect", "Welcome", "Request Access", "Messaging", "Chat",
                                    "Notifications")
        self.button_bar.add_listener("Disconnect", self.disconnect_button_clicked_listener)
        self.button_bar.add_listener("Welcome", self.button_clicked_listener)
        self.button_bar.add_listener("Request Access", self.button_clicked_listener)
        self.button_bar.add_listener("Messaging", self.button_clicked_listener)
        self.button_bar.add_listener("Chat", self.button_clicked_listener)
        self.button_bar.add_listener("Notifications", self.button_clicked_listener)
        self.layout().addWidget(self.button_bar)

        self.enable_all_buttons(False)

        self.remotes = {}

    @pyqtSlot()
    def tab_changed(self):
        if self.remote_systems_tab_group.currentWidget() is None:
            self.button_bar.highlight_button(None)
            self.enable_all_buttons(False)
        else:
            current_tab = self.remote_systems_tab_group.currentWidget()
            self.button_bar.highlight_button(current_tab.button_bar_selected_name)
            self.enable_all_buttons(True)
            self.__update_request_access_button(current_tab.remote_system)

    def __update_request_access_button(self, remote_system) -> None:
        has_all_credentials = bool(
            remote_system and remote_system.userId and remote_system.userName and remote_system.password)
        self.button_bar.set_state(not has_all_credentials, "Request Access")

    def add_new_connection(self, remote_name, session_id, remote_system=None):
        self.remotes[remote_name] = session_id
        remote_tab = RemoteTab(remote_name, session_id, self.__controller, self.__notif_controller,
                               self.__access_request_controller, self.__welcome_controller,
                               self.__messaging_controller, remote_system)
        tab_index = self.remote_systems_tab_group.addTab(remote_tab, remote_name)
        self.remote_systems_tab_group.setCurrentIndex(tab_index)
        remote_tab.select_content("Welcome")
        remote_tab.button_bar_selected_name = "Welcome"
        self.button_bar.highlight_button("Welcome")

    def button_clicked_listener(self, button: QtWidgets.QPushButton) -> None:
        if button is None:
            return
        # - change view displayed
        self.remote_systems_tab_group.currentWidget().select_content(button.text())
        # - highlight the clicked button
        self.button_bar.highlight_button(button.text())
        self.remote_systems_tab_group.currentWidget().button_bar_selected_name = button.text()

    def disconnect_button_clicked_listener(self, button: QtWidgets.QPushButton) -> None:
        if self.remote_systems_tab_group.currentWidget() is not None:
            self.remotes.pop(self.remote_systems_tab_group.currentWidget().name)
            self.remote_systems_tab_group.currentWidget().destroy_tab()
            self.remote_systems_tab_group.removeTab(self.remote_systems_tab_group.currentIndex())

    def enable_all_buttons(self, enabled: bool) -> None:
        self.button_bar.setDisabled(not enabled)


"""
The RemoteTab object will be a container for all of the selectable views that appear in the button bar.  
Each remote session established will have a corresponding instance of RemoteTab.
"""


class ConnectionStatusBanner(QtWidgets.QFrame):
    TIMESTAMP_FORMAT = "yyyy-MM-dd HH:mm:ss"

    def __init__(self, system_key, settings=None, parent=None):
        super().__init__(parent)
        self.setObjectName("connection_status_banner")
        self.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)

        self.__settings = settings or QtCore.QSettings("SubSpace", "SubSpace-UI")
        self.__settings_group = "connectionStats/{0}".format(system_key)
        self.__start_timestamp_key = self.__settings_group + "/lastConnectionStartedAt"
        self.__duration_key = self.__settings_group + "/lastConnectionDurationSeconds"
        self.__connection_started_at = QtCore.QDateTime.currentDateTime()
        self.__elapsed_timer = QtCore.QElapsedTimer()
        self.__elapsed_timer.start()

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        self.connection_start_label = QtWidgets.QLabel(self)
        self.connection_start_label.setObjectName("connection_start_timestamp")
        layout.addWidget(self.connection_start_label)

        self.connection_duration_label = QtWidgets.QLabel(self)
        self.connection_duration_label.setObjectName("connection_duration")
        layout.addWidget(self.connection_duration_label)

        self.last_connection_label = QtWidgets.QLabel(self)
        self.last_connection_label.setObjectName("last_connection_timestamp")
        layout.addWidget(self.last_connection_label)

        self.last_connection_duration_label = QtWidgets.QLabel(self)
        self.last_connection_duration_label.setObjectName("last_connection_duration")
        layout.addWidget(self.last_connection_duration_label)
        layout.addStretch()

        self.reset_button = create_button(self, "Reset", True)
        self.reset_button.setObjectName("reset_connection_stats_button")
        self.reset_button.clicked.connect(self.reset_stats)
        layout.addWidget(self.reset_button)

        self.__load_last_connection()
        self.connection_start_label.setText(
            "Connected: {0}".format(self.__connection_started_at.toString(self.TIMESTAMP_FORMAT)))
        self.__update_duration()

        self.__duration_timer = QtCore.QTimer(self)
        self.__duration_timer.timeout.connect(self.__update_duration)
        self.__duration_timer.start(1000)
        self.setMaximumHeight(self.sizeHint().height() + 4)

    def __load_last_connection(self):
        stored_timestamp = self.__settings.value(self.__start_timestamp_key, "", type=str)
        last_connection = QtCore.QDateTime.fromString(stored_timestamp, QtCore.Qt.ISODate)
        if last_connection.isValid():
            display_value = last_connection.toLocalTime().toString(self.TIMESTAMP_FORMAT)
        else:
            display_value = "Never"
        self.last_connection_label.setText("Last connection: {0}".format(display_value))

        duration_seconds = self.__settings.value(self.__duration_key, -1, type=int)
        if duration_seconds >= 0:
            duration_value = self.__format_duration(duration_seconds)
        else:
            duration_value = "Never"
        self.last_connection_duration_label.setText("Last duration: {0}".format(duration_value))

    @staticmethod
    def __format_duration(total_seconds):
        hours, remainder = divmod(total_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        return "{0:02d}:{1:02d}:{2:02d}".format(hours, minutes, seconds)

    @pyqtSlot()
    def __update_duration(self):
        total_seconds = self.__elapsed_timer.elapsed() // 1000
        self.connection_duration_label.setText("Duration: {0}".format(self.__format_duration(total_seconds)))

    @pyqtSlot()
    def reset_stats(self):
        self.__settings.remove(self.__settings_group)
        self.__settings.sync()
        self.last_connection_label.setText("Last connection: Never")
        self.last_connection_duration_label.setText("Last duration: Never")

    def stop(self):
        self.__duration_timer.stop()
        self.__settings.setValue(
            self.__start_timestamp_key, self.__connection_started_at.toString(QtCore.Qt.ISODate))
        self.__settings.setValue(self.__duration_key, self.__elapsed_timer.elapsed() // 1000)
        self.__settings.sync()


class RemoteTab(QtWidgets.QWidget):
    def __init__(self, name, session_id, client_controller: ClientController,
                 notification_controller: NotificationController,
                 access_request_controller: AccessRequestController, welcome_controller: WelcomeController,
                 messaging_controller: MessagingController, remote_system=None):
        super().__init__()
        self.__controller = client_controller
        self.__notif_controller = notification_controller
        self.__name = name
        self.__session_id = session_id
        self.remote_system = remote_system

        self.__button_bar_selected_name = None
        self.setLayout(QVBoxLayout())

        if remote_system is not None and remote_system.addressBookId is not None:
            system_key = "addressBook-{0}".format(remote_system.addressBookId)
        elif remote_system is not None and remote_system.ipAddress:
            system_key = "address-{0}".format(remote_system.ipAddress.replace("/", "_"))
        else:
            system_key = "name-{0}".format(name.replace("/", "_"))
        self.connection_status_banner = ConnectionStatusBanner(system_key, parent=self)
        self.layout().addWidget(self.connection_status_banner)

        # create and store all views...
        self.welcome = WelcomeView(session_id, welcome_controller, client_controller)
        self.notifications = NotificationView(session_id, self.__notif_controller, client_controller)
        self.access_request = AccessRequestView(session_id, access_request_controller, client_controller)
        self.messaging = MessagingView(session_id, client_controller, messaging_controller)
        self.chat = ChatView(session_id, client_controller)

    def select_content(self, label: str) -> None:
        self.welcome.setVisible(False)
        self.layout().removeWidget(self.welcome)

        self.notifications.setVisible(False)
        self.layout().removeWidget(self.notifications)

        self.access_request.setVisible(False)
        self.layout().removeWidget(self.access_request)

        self.messaging.setVisible(False)
        self.layout().removeWidget(self.messaging)

        self.chat.setVisible(False)
        self.layout().removeWidget(self.chat)

        match label:
            case "Request Access":
                self.layout().addWidget(self.access_request)
                self.access_request.setVisible(True)
            case "Messaging":
                self.layout().addWidget(self.messaging)
                self.messaging.setVisible(True)
                self.messaging.refresh_recipient_users()
            case "Notifications":
                self.layout().addWidget(self.notifications)
                self.notifications.setVisible(True)
            case "Chat":
                self.layout().addWidget(self.chat)
                self.chat.setVisible(True)
            case "Welcome":
                self.layout().addWidget(self.welcome)
                self.welcome.setVisible(True)
            case "Disconnect":
                pass

    def destroy_tab(self):
        self.connection_status_banner.stop()
        SessionFactory.instance().destroy_session(self.session_id)

    @property
    def button_bar_selected_name(self) -> str:
        return self.__button_bar_selected_name

    @button_bar_selected_name.setter
    def button_bar_selected_name(self, value: str) -> None:
        self.__button_bar_selected_name = value

    @property
    def session_id(self) -> str:
        return self.__session_id

    @property
    def name(self) -> str:
        return self.__name
