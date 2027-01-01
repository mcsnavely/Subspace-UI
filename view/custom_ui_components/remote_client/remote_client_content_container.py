# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import logging

from PyQt6 import QtWidgets, QtCore
from PyQt6.QtCore import pyqtSlot
from PyQt6.QtWidgets import QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem
from utils.color_scheme import status_color

from controller.access_request_controller import AccessRequestController
from controller.client_controller import ClientController
from controller.chat_controller import ChatController
from controller.notification_controller import NotificationController
from controller.messaging_controller import MessagingController
from controller.services.session.session_factory import SessionFactory
from controller.welcome_controller import WelcomeController
from view.custom_ui_components.custom_ui_controls.button_bar import ButtonBar
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout
from view.custom_ui_components.custom_ui_controls.compact_layout import CompactTabWidget, contain_layout
from view.custom_ui_components.custom_ui_controls.custom_buttons import create_button
from view.custom_ui_components.custom_ui_controls.custom_text_input import AutoClearingLineInput
from view.custom_ui_components.remote_client.views.access_request_view import AccessRequestView
from view.custom_ui_components.remote_client.views.chat_view import ChatView
from view.custom_ui_components.remote_client.views.messaging_view import MessagingView
from view.custom_ui_components.remote_client.views.notification_view import NotificationView
from view.custom_ui_components.remote_client.views.welcome_view import WelcomeView
from view.custom_ui_components.remote_client.views.user_list_view import UserListView
from view.custom_ui_components.remote_client.views.files_view import FilesView
from view.custom_ui_components.remote_client.views.plugins_view import PluginsView
from view.custom_ui_components.remote_client.service_visibility import ServiceVisibility


logger = logging.getLogger(__name__)


CLIENT_VIEW_SERVICES = {
    "Welcome": (("WelcomeComponent", "GET_ALL_WELCOME_ENTRIES"),),
    "Request Access": (("AdminComponent", "REQUEST_REGISTRATION_FORM"),),
    "Messaging": (("MessageBoardComponent", "GET_TOPICS"),),
    "Chat": (("ChatComponent", "GET_CREATED_ROOMS"), ("ChatComponent", "GET_JOINED_ROOMS")),
    "Notifications": (("NotificationComponent", "GET_NOTIFICATIONS_FOR_USER"),),
    "List All Users": (("AdminComponent", "GET_ALL_USERS_WITH_STATUS"),),
    "Files": (("FileComponent", "GET_FILE_ENTRIES"),),
    "Plug-ins": (("PluginComponent", "GET_PLUGINS"),),
}

"""
This component will contain all the remote system controls and sessions.  Each session will get its own tab.
"""

"""
User Search Tab content 
"""


class SearchTab(QtWidgets.QWidget):

    def __init__(self, tab_widget, client_controller, system_properties_model):
        super().__init__()
        self.setObjectName("search_tab")
        self.__client_controller = client_controller
        self.__system_properties_model = system_properties_model

        tab_widget.addTab(self, "User System Search")

        layout = QVBoxLayout()
        self.setLayout(layout)

        search_input_layout = QHBoxLayout()
        layout.addLayout(search_input_layout)

        results_layout = QHBoxLayout()
        layout.addLayout(results_layout)

        button_layout = ButtonFlowLayout()
        layout.addLayout(button_layout)

        search_input = AutoClearingLineInput(initial_text="Search For")
        self.search_input = search_input
        search_input.setMaxLength(128)
        search_input.setMinimumSize(180, 30)
        search_input_layout.addWidget(search_input)
        results_list = QListWidget()
        self.results_list = results_list
        results_list.setMinimumSize(180, 120)
        results_layout.addWidget(results_list)

        self.search_button = create_button(self, "Search", False)
        button_layout.addWidget(self.search_button)
        self.search_button.clicked.connect(self.search_button_clicked)

        self.update_search_button = create_button(self, "Update Search Results", False)
        button_layout.addWidget(self.update_search_button)
        self.update_search_button.clicked.connect(self.update_search_button_clicked)

        self.__client_controller.search_model.search_model_changed.connect(self.search_results_change)
        search_input.textChanged.connect(self.search_text_changed)

    def __local_system_name(self):
        properties = self.__system_properties_model.contents
        if properties is None:
            return ""
        system_name = properties.get_system_name()[1]
        return system_name.strip() if isinstance(system_name, str) else ""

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
            origin_system_name = self.__local_system_name() or "Unknown"
            self.__client_controller.send_search_request(self.search_input.text(), origin_system_name)

    @pyqtSlot()
    def update_search_button_clicked(self):
        self.__client_controller.update_search_results()

    @pyqtSlot()
    def search_results_change(self):
        if self.__client_controller.search_model.is_final_result_set:
            self.search_button.setEnabled(True)

        model = self.__client_controller.search_model.contents
        for result in model:
            for new_item in self.__search_result_items(result):
                items = [self.results_list.item(x) for x in range(self.results_list.count())]
                if new_item not in items:
                    self.results_list.addItem(new_item)

    @staticmethod
    def __search_result_items(result) -> list:
        """One item per match, labelled with the system the user was found on when the server reports it."""
        matches = result.get("matches") or []
        if matches:
            return [SearchResultListItem(match.get("systemAddress") or "", match.get("systemName") or "",
                                         "{0},{1}:{2}".format(match.get("firstName", ""), match.get("lastName", ""),
                                                              match.get("ipAddress", "")),
                                         match.get("systemId") or "")
                    for match in matches]
        return [SearchResultListItem(result["respondingIpAddress"], result["respondingSystemName"], matching_ip)
                for matching_ip in result["matchingIps"]]


class SearchResultListItem(QListWidgetItem):
    def __init__(self, responding_system_ip, responding_system_name, matching_ip, system_id=""):
        super().__init__()
        # servers on different hosts can share a name and address; the id tells their users apart
        self.__system_id = system_id

        self.__responding_system_ip = "Responding System UNKNOWN"
        if len(responding_system_ip) > 0:
            self.__responding_system_ip = responding_system_ip

        self.__responding_system_name = "Responding System Name UNKNOWN"
        if len(responding_system_name) > 0:
            self.__responding_system_name = responding_system_name

        self.__matching_ip = "UNKNOWN MATCH"
        if len(matching_ip) > 0:
            self.__matching_ip = matching_ip

        self.setForeground(status_color("attention"))
        self.setText("[ {0} ]  [ {1} ]  [ {2} ]".format(self.__responding_system_ip, self.responding_system_name,
                                                        self.__matching_ip))

    def __eq__(self, other):
        if not isinstance(other, SearchResultListItem):
            return NotImplemented

        return (self.__matching_ip == other.matching_ip
                and self.__responding_system_ip == other.responding_system_ip
                and self.__system_id == other.system_id)

    @property
    def system_id(self) -> str:
        return self.__system_id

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
    remote_disconnected = QtCore.pyqtSignal(str)
    navigation_changed = QtCore.pyqtSignal()

    def __init__(self, tab_widget, client_controller: ClientController, notification_controller: NotificationController,
                 access_request_controller: AccessRequestController, welcome_controller: WelcomeController,
                 messaging_controller: MessagingController, chat_controller: ChatController):
        super().__init__()
        self.__controller = client_controller
        self.__notif_controller = notification_controller
        self.__access_request_controller = access_request_controller
        self.__welcome_controller = welcome_controller
        self.__messaging_controller = messaging_controller
        self.__chat_controller = chat_controller
        self.setObjectName("system_browser_tab")
        tab_widget.addTab(self, "System Browser")

        self.setLayout(QVBoxLayout())

        self.remote_systems_tab_group = CompactTabWidget()
        self.remote_systems_tab_group.setLayoutDirection(QtCore.Qt.LayoutDirection.LeftToRight)
        self.remote_systems_tab_group.setTabPosition(QtWidgets.QTabWidget.TabPosition.North)
        self.remote_systems_tab_group.setTabShape(QtWidgets.QTabWidget.TabShape.Rounded)
        self.remote_systems_tab_group.currentChanged.connect(self.tab_changed)
        self.layout().addWidget(self.remote_systems_tab_group)

        self.button_bar = ButtonBar(True, "Disconnect", "Welcome", "Request Access", "Messaging", "Chat",
                                    "Notifications", "List All Users", "Files", "Plug-ins")
        self.button_bar.add_listener("Disconnect", self.disconnect_button_clicked_listener)
        self.button_bar.add_listener("Welcome", self.button_clicked_listener)
        self.button_bar.add_listener("Request Access", self.button_clicked_listener)
        self.button_bar.add_listener("Messaging", self.button_clicked_listener)
        self.button_bar.add_listener("Chat", self.button_clicked_listener)
        self.button_bar.add_listener("Notifications", self.button_clicked_listener)
        self.button_bar.add_listener("List All Users", self.button_clicked_listener)
        self.button_bar.add_listener("Files", self.button_clicked_listener)
        self.button_bar.add_listener("Plug-ins", self.button_clicked_listener)
        self.layout().addWidget(self.button_bar)

        self.enable_all_buttons(False)
        contain_layout(self.button_bar)

        self.remotes = {}
        self.__notification_unread_by_session = {}

    @pyqtSlot()
    def tab_changed(self):
        if self.remote_systems_tab_group.currentWidget() is None:
            self.button_bar.highlight_button(None)
            self.enable_all_buttons(False)
            for label in CLIENT_VIEW_SERVICES:
                self.button_bar.get_button(label).setProperty("serviceAvailable", False)
        else:
            current_tab = self.remote_systems_tab_group.currentWidget()
            self.button_bar.set_notification_unread(
                self.__notification_unread_by_session.get(current_tab.session_id, False))
            self.button_bar.highlight_button(current_tab.button_bar_selected_name)
            self.enable_all_buttons(True)
            self.button_bar.set_state(not current_tab.is_administrator, "Disconnect")
            self.__update_request_access_button(current_tab)
            for label in CLIENT_VIEW_SERVICES:
                self.button_bar.get_button(label).setProperty(
                    "serviceAvailable", current_tab.can_select_content(label))
        self.navigation_changed.emit()

    @pyqtSlot(str, bool)
    def notification_status_changed(self, session_id: str, unread: bool) -> None:
        self.__notification_unread_by_session[session_id] = unread
        current_tab = self.remote_systems_tab_group.currentWidget()
        if current_tab is not None and current_tab.session_id == session_id:
            self.button_bar.set_notification_unread(unread)
        self.navigation_changed.emit()

    def __update_request_access_button(self, current_tab) -> None:
        self.button_bar.set_state(current_tab.can_select_content("Request Access"), "Request Access")

    def add_new_connection(self, remote_name, session_id, remote_system=None, is_administrator=False):
        self.remotes[remote_name] = session_id
        remote_tab = RemoteTab(remote_name, session_id, self.__controller, self.__notif_controller,
                               self.__access_request_controller, self.__welcome_controller,
                               self.__messaging_controller, self.__chat_controller, remote_system,
                               is_administrator=is_administrator)
        self.__notification_unread_by_session[session_id] = remote_tab.has_unread_notifications
        remote_tab.notification_status_changed.connect(self.notification_status_changed)
        remote_tab.chat_navigation_requested.connect(
            lambda room_key, tab=remote_tab: self.__show_chat_room(tab, room_key))
        remote_tab.services.changed.connect(self.tab_changed)
        remote_tab.request_access_submitted.connect(self.tab_changed)
        tab_index = self.remote_systems_tab_group.addTab(remote_tab, remote_name)
        self.remote_systems_tab_group.setCurrentIndex(tab_index)
        remote_tab.show_available_content()
        self.tab_changed()

    def button_clicked_listener(self, button: QtWidgets.QPushButton) -> None:
        if button is None or not button.isEnabled():
            return
        current_tab = self.remote_systems_tab_group.currentWidget()
        if current_tab is None or not current_tab.can_select_content(button.text()):
            return
        if button.text() == "Notifications":
            current_tab.clear_notification_indicator()
        # - change view displayed
        current_tab.select_content(button.text())
        # - highlight the clicked button
        self.button_bar.highlight_button(button.text())
        current_tab.button_bar_selected_name = button.text()
        self.navigation_changed.emit()

    def __show_chat_room(self, remote_tab, room_key: str) -> None:
        if not remote_tab.can_select_content("Chat"):
            return
        tab_index = self.remote_systems_tab_group.indexOf(remote_tab)
        if tab_index >= 0:
            self.remote_systems_tab_group.setCurrentIndex(tab_index)
        remote_tab.select_content("Chat")
        remote_tab.button_bar_selected_name = "Chat"
        self.button_bar.highlight_button("Chat")
        self.navigation_changed.emit()

    def disconnect_button_clicked_listener(self, button: QtWidgets.QPushButton) -> None:
        if self.remote_systems_tab_group.currentWidget() is not None:
            current_tab = self.remote_systems_tab_group.currentWidget()
            self.remove_remote_connection(current_tab.session_id)

    def remove_remote_connection(self, session_id: str) -> None:
        for index in range(self.remote_systems_tab_group.count()):
            tab = self.remote_systems_tab_group.widget(index)
            if tab.session_id == session_id and not tab.is_administrator:
                self.remotes.pop(tab.name, None)
                self.__notification_unread_by_session.pop(session_id, None)
                tab.destroy_tab()
                self.remote_systems_tab_group.removeTab(index)
                self.remote_disconnected.emit(session_id)
                self.navigation_changed.emit()
                return

    def enable_all_buttons(self, enabled: bool) -> None:
        self.button_bar.setDisabled(not enabled)


"""
The RemoteTab object will be a container for all of the selectable views that appear in the button bar.  
Each remote session established will have a corresponding instance of RemoteTab.
"""


class ConnectionStatusBanner(QtWidgets.QFrame):
    TIMESTAMP_FORMAT = "yy-MM-dd HH:mm"

    def __init__(self, system_key, settings=None, parent=None):
        super().__init__(parent)
        self.setObjectName("connection_status_banner")
        self.setFrameShape(QtWidgets.QFrame.Shape.StyledPanel)
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Preferred, QtWidgets.QSizePolicy.Policy.Fixed)

        self.__settings = settings or QtCore.QSettings("SubSpace", "SubSpace-UI")
        self.__settings_group = "connectionStats/{0}".format(system_key)
        self.__start_timestamp_key = self.__settings_group + "/lastConnectionStartedAt"
        self.__duration_key = self.__settings_group + "/lastConnectionDurationSeconds"
        self.__connection_started_at = QtCore.QDateTime.currentDateTime()
        self.__elapsed_timer = QtCore.QElapsedTimer()
        self.__elapsed_timer.start()

        layout = QtWidgets.QGridLayout(self)
        layout.setContentsMargins(6, 3, 6, 3)
        layout.setHorizontalSpacing(8)
        layout.setVerticalSpacing(2)
        layout.setColumnStretch(0, 1)
        self.connection_start_label = QtWidgets.QLabel(self)
        self.connection_start_label.setObjectName("connection_start_timestamp")
        layout.addWidget(self.connection_start_label, 0, 0)

        self.connection_duration_label = QtWidgets.QLabel(self)
        self.connection_duration_label.setObjectName("connection_duration")
        layout.addWidget(self.connection_duration_label, 0, 1)

        self.last_connection_label = QtWidgets.QLabel(self)
        self.last_connection_label.setObjectName("last_connection_timestamp")
        layout.addWidget(self.last_connection_label, 1, 0)

        self.last_connection_duration_label = QtWidgets.QLabel(self)
        self.last_connection_duration_label.setObjectName("last_connection_duration")
        layout.addWidget(self.last_connection_duration_label, 1, 1)
        for label in (self.connection_start_label, self.last_connection_label):
            label.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Preferred)

        self.__load_last_connection()
        self.connection_start_label.setText(
            "Connected: {0}".format(self.__connection_started_at.toString(self.TIMESTAMP_FORMAT)))
        self.connection_start_label.setToolTip(
            "Connected: " + self.__connection_started_at.toString("yyyy-MM-dd HH:mm:ss"))
        self.__update_duration()

        self.__duration_timer = QtCore.QTimer(self)
        self.__duration_timer.timeout.connect(self.__update_duration)
        self.__duration_timer.start(1000)

    def __load_last_connection(self):
        stored_timestamp = self.__settings.value(self.__start_timestamp_key, "", type=str)
        last_connection = QtCore.QDateTime.fromString(stored_timestamp, QtCore.Qt.DateFormat.ISODate)
        if last_connection.isValid():
            display_value = last_connection.toLocalTime().toString(self.TIMESTAMP_FORMAT)
        else:
            display_value = "Never"
        self.last_connection_label.setText("Previous: {0}".format(display_value))
        self.last_connection_label.setToolTip(
            "Last connection: " + (last_connection.toLocalTime().toString("yyyy-MM-dd HH:mm:ss")
                                   if last_connection.isValid() else "Never"))

        duration_seconds = self.__settings.value(self.__duration_key, -1, type=int)
        if duration_seconds >= 0:
            duration_value = self.__format_duration(duration_seconds)
        else:
            duration_value = "Never"
        self.last_connection_duration_label.setText(duration_value)
        self.last_connection_duration_label.setToolTip("Last duration: " + duration_value)

    @staticmethod
    def __format_duration(total_seconds):
        hours, remainder = divmod(total_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        return "{0:02d}:{1:02d}:{2:02d}".format(hours, minutes, seconds)

    @pyqtSlot()
    def __update_duration(self):
        total_seconds = self.__elapsed_timer.elapsed() // 1000
        duration = self.__format_duration(total_seconds)
        self.connection_duration_label.setText(duration)
        self.connection_duration_label.setToolTip("Current duration: " + duration)

    def stop(self):
        self.__duration_timer.stop()
        self.__settings.setValue(
            self.__start_timestamp_key, self.__connection_started_at.toString(QtCore.Qt.DateFormat.ISODate))
        self.__settings.setValue(self.__duration_key, self.__elapsed_timer.elapsed() // 1000)
        self.__settings.sync()


class RemoteTab(QtWidgets.QWidget):
    chat_navigation_requested = QtCore.pyqtSignal(str)
    notification_status_changed = QtCore.pyqtSignal(str, bool)
    request_access_submitted = QtCore.pyqtSignal()

    def __init__(self, name, session_id, client_controller: ClientController,
                 notification_controller: NotificationController,
                 access_request_controller: AccessRequestController, welcome_controller: WelcomeController,
                 messaging_controller: MessagingController, chat_controller: ChatController,
                 remote_system=None, is_administrator=False):
        super().__init__()
        self.__controller = client_controller
        self.__notif_controller = notification_controller
        self.__chat_controller = chat_controller
        self.__name = name
        self.__session_id = session_id
        self.remote_system = remote_system
        self.is_administrator = is_administrator
        self.__request_access_submitted = False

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
        self.access_request = AccessRequestView(session_id, access_request_controller, client_controller)
        self.access_request.setDisabled(is_administrator)
        self.welcome.session.registration_form_model.registration_status_changed.connect(
            self.__registration_status_changed)
        self.messaging = MessagingView(session_id, client_controller, messaging_controller)
        self.chat = ChatView(session_id, client_controller, chat_controller)
        self.notifications = NotificationView(session_id, self.__notif_controller, client_controller)
        self.user_list = UserListView(session_id, client_controller)
        self.files = FilesView(session_id, client_controller)
        self.plugins = PluginsView(session_id, client_controller)
        self.__has_unread_notifications = False
        self.notifications.session.notification_model.new_notifications_received.connect(
            self.new_notifications_received)
        self.notifications.chat_invite_join_requested.connect(self.join_chat_invite)
        self.notifications.chat_invite_ignore_requested.connect(self.ignore_chat_invite)
        self.__chat_controller.action_completed.connect(self.chat_action_completed)
        self.__pending_chat_notifications = {}
        self.services = ServiceVisibility(self.welcome.session.available_services_model, self)
        self.__bind_service_controls()
        self.services.changed.connect(self.show_available_content)
        self.show_available_content()

    def __bind_service_controls(self) -> None:
        bindings = {
            "ChatComponent": {
                "START_ROOM": (self.chat.new_room_button,),
                "JOIN_ROOM": (self.chat.join_room_button,
                              self.notifications.notifications_dash.join_chat_room_button),
                "INVITE_TO_ROOM": (self.chat.invite_users_button,),
                "LEAVE_ROOM": (self.chat.leave_room_button,),
                "DELETE_ROOM": (self.chat.delete_room_button,),
                "KICK_ROOM_MEMBER": (self.chat.kick_member_button,),
                "SEND_MESSAGE": (self.chat.send_button, self.chat.message_input),
                "IGNORE_ROOM_INVITE": (self.notifications.notifications_dash.ignore_chat_invite_button,),
            },
            "MessageBoardComponent": {
                "GET_MESSAGES_BY_TOPIC": (self.messaging.topics_list,),
                "ADD_TOPIC": (self.messaging.new_topic_button,),
                "UPDATE_TOPIC": (self.messaging.edit_topic_button,),
                "DELETE_TOPIC": (self.messaging.remove_topic_button,),
                "ADD_MESSAGE": (self.messaging.new_message_button, self.messaging.reply_message_button),
                "UPDATE_MESSAGE": (self.messaging.edit_message_button,),
                "DELETE_MESSAGE": (self.messaging.remove_message_button,),
            },
            "NotificationComponent": {
                "CREATE_NOTIFICATION": (self.notifications.notifications_dash.compose_button,),
                "DELETE_USER_NOTIFICATION": (self.notifications.notifications_dash.delete_button,),
                "MARK_NOTIFICATION": (self.notifications.notifications_dash.mark_unread_button,),
            },
            "AdminComponent": {
                "PROCESS_REGISTRATION_FORM": (self.access_request.submit_button,),
                "DISCONNECT_USERS": (self.user_list.force_offline_button,),
                "REGISTRATION_ACCEPTED": (self.notifications.notifications_dash.approve_button,),
                "REGISTRATION_REJECTED": (self.notifications.notifications_dash.reject_button,),
            },
            "FileComponent": {
                "GET_FILE_ENTRIES": (self.files.refresh_button,),
                "BEGIN_FILE_DOWNLOAD": (self.files.download_button,),
                "BEGIN_FILE_UPLOAD": (self.files.upload_button,),
            },
            "PluginComponent": {
                "GET_PLUGINS": (self.plugins.refresh_button, self.plugins.selection),
            },
        }
        for component, actions in bindings.items():
            for action, widgets in actions.items():
                for widget in widgets:
                    self.services.bind(widget, (component, action))
        for widget in (self.messaging.new_message_button, self.messaging.reply_message_button,
                       self.messaging.edit_message_button, self.chat.invite_users_button):
            self.services.bind(widget, ("AdminComponent", "GET_ALL_USERS"))
        self.services.bind(self.notifications.notifications_dash.compose_button,
                           ("AdminComponent", "GET_ALL_USERS_WITH_STATUS"))
        for action in ("WRITE_FILE_CHUNK", "COMPLETE_FILE_UPLOAD", "CANCEL_FILE_UPLOAD"):
            self.services.bind(self.files.upload_button, ("FileComponent", action))
        for action in ("READ_FILE_CHUNK", "CANCEL_FILE_DOWNLOAD"):
            self.services.bind(self.files.download_button, ("FileComponent", action))

    @property
    def has_credentials(self) -> bool:
        """True when the system was saved with a password, so the server session is a logged-on user, not a guest."""
        return bool(self.remote_system and self.remote_system.password)

    def can_select_content(self, label: str) -> bool:
        return (label in CLIENT_VIEW_SERVICES
                and not (label == "Request Access"
                         and (self.is_administrator or self.__request_access_submitted
                              or self.has_credentials))
                and self.services.allows(*CLIENT_VIEW_SERVICES[label]))

    @pyqtSlot()
    def __registration_status_changed(self) -> None:
        if self.__request_access_submitted or not self.welcome.session.registration_form_model.is_accepted:
            return
        self.__request_access_submitted = True
        logger.info("Access request submitted for session %s; hiding navigation until disconnect.", self.__session_id)
        self.show_available_content()
        self.request_access_submitted.emit()

    @QtCore.pyqtSlot()
    def show_available_content(self) -> None:
        label = self.button_bar_selected_name
        if label is not None and self.can_select_content(label):
            return
        label = next((name for name in CLIENT_VIEW_SERVICES if self.can_select_content(name)), None)
        self.select_content(label)
        self.button_bar_selected_name = label

    @pyqtSlot()
    def new_notifications_received(self) -> None:
        self.__has_unread_notifications = True
        self.notification_status_changed.emit(self.__session_id, self.__has_unread_notifications)

    def clear_notification_indicator(self) -> None:
        self.__has_unread_notifications = False
        self.notification_status_changed.emit(self.__session_id, self.__has_unread_notifications)

    @pyqtSlot(str, str, str)
    def join_chat_invite(self, session_id: str, room_key: str, notification_id: str) -> None:
        if session_id != self.__session_id:
            return
        self.__pending_chat_notifications[("JOIN_ROOM", room_key)] = notification_id
        try:
            self.__chat_controller.join_room(session_id, room_key)
        except (OSError, RuntimeError, ValueError) as error:
            self.__pending_chat_notifications.pop(("JOIN_ROOM", room_key), None)
            self.notifications.notifications_dash.enable_chat_invite_actions()
            QtWidgets.QMessageBox.warning(self, "Chat invitation", str(error))

    @pyqtSlot(str, str, str)
    def ignore_chat_invite(self, session_id: str, room_key: str, notification_id: str) -> None:
        if session_id != self.__session_id:
            return
        self.__pending_chat_notifications[("IGNORE_ROOM_INVITE", room_key)] = notification_id
        try:
            self.__chat_controller.ignore_room_invite(session_id, room_key)
        except (OSError, RuntimeError, ValueError) as error:
            self.__pending_chat_notifications.pop(("IGNORE_ROOM_INVITE", room_key), None)
            self.notifications.notifications_dash.enable_chat_invite_actions()
            QtWidgets.QMessageBox.warning(self, "Chat invitation", str(error))

    @pyqtSlot(str, str, str, str, str)
    def chat_action_completed(self, session_id: str, action: str, room_key: str,
                              response_code: str, error_message: str) -> None:
        if session_id != self.__session_id:
            return
        notification_id = self.__pending_chat_notifications.pop((action, room_key), None)
        if notification_id is not None and response_code == "OK":
            session = SessionFactory.instance().get_session(session_id)
            if session is not None:
                user_id = session.user_id
                self.__notif_controller.delete_notifications(session_id, notification_id, user_id)
                self.__notif_controller.request_notifications(session_id, user_id)
        elif notification_id is not None:
            self.notifications.notifications_dash.enable_chat_invite_actions()
        if action == "JOIN_ROOM" and response_code == "OK":
            self.chat_navigation_requested.emit(room_key)
        elif action in {"JOIN_ROOM", "IGNORE_ROOM_INVITE"} and response_code not in {"", "OK"}:
            QtWidgets.QMessageBox.warning(self, "Chat invitation", error_message or response_code)

    def select_content(self, label: str | None) -> None:
        if label is not None and not self.can_select_content(label):
            return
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

        self.user_list.setVisible(False)
        self.layout().removeWidget(self.user_list)
        self.files.setVisible(False)
        self.layout().removeWidget(self.files)
        self.plugins.setVisible(False)
        self.layout().removeWidget(self.plugins)

        match label:
            case "Plug-ins":
                self.layout().addWidget(self.plugins)
                self.plugins.setVisible(True)
                self.plugins.refresh()
            case "Files":
                self.layout().addWidget(self.files)
                self.files.setVisible(True)
                self.files.refresh()
            case "List All Users":
                self.layout().addWidget(self.user_list)
                self.user_list.setVisible(True)
                self.user_list.refresh()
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
                self.__notif_controller.request_notifications(
                    self.__session_id, self.notifications.session.user_id)
            case "Chat":
                self.layout().addWidget(self.chat)
                self.chat.setVisible(True)
                self.messaging.refresh_recipient_users()
            case "Welcome":
                self.layout().addWidget(self.welcome)
                self.welcome.setVisible(True)
            case "Disconnect":
                pass

    def destroy_tab(self):
        if self.is_administrator:
            return
        self.connection_status_banner.stop()
        self.files.cancel()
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
    def has_unread_notifications(self) -> bool:
        return self.__has_unread_notifications

    @property
    def name(self) -> str:
        return self.__name
