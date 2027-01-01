# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtWidgets, QtCore, QtGui
from PyQt6.QtCore import pyqtSlot
from PyQt6.QtWidgets import QVBoxLayout, QHBoxLayout, QListWidget
import logging

from controller.access_request_controller import AccessRequestController
from controller.client_controller import ClientController
from controller.chat_controller import ChatController
from controller.data_transfer_objects.remote_system_dto import SystemBuilder
from controller.messaging_controller import MessagingController
from controller.notification_controller import NotificationController
from controller.services.session.session_factory import SessionFactory
from controller.welcome_controller import WelcomeController
from model.system_properties_model import SystemPropertiesModel
from model.remote_systems_model import RemoteSystemsModel
from utils.avatar import avatar_pixmap
from utils.color_scheme import status_color
from utils.remote_endpoint import parse_remote_endpoint
from view.custom_ui_components.custom_ui_controls.compact_layout import CompactTabWidget, contain_layout
from view.custom_ui_components.remote_client.remote_client_content_container import SystemBrowserTab, SearchTab
from view.custom_ui_components.remote_client.service_visibility import ServiceVisibility
from view.dialog.add_system_dialog import AddSystemDialog
from view.dialog.settings_window import ProfileSystem
from view.dialog.update_system_dialog import UpdateSystemDialog


logger = logging.getLogger(__name__)

# Sidebar label -> the button bar label that drives the same view.
NAVIGATION_ITEMS = (
    ("Welcome", "Welcome"), ("Request Access", "Request Access"), ("Messaging", "Messaging"),
    ("Chat", "Chat"), ("Notifications", "Notifications"), ("Files", "Files"), ("Plug-ins", "Plug-ins"),
    ("People", "List All Users"), ("Disconnect", "Disconnect"))
SEARCH_LABEL = "User System Search"
SIDEBAR_AVATAR_SIZE = 28


def _create_system_action_icon(action, palette):
    icon = QtGui.QIcon()
    icon_colors = (
        (QtGui.QIcon.Mode.Normal, palette.color(QtGui.QPalette.ColorGroup.Active, QtGui.QPalette.ColorRole.ButtonText)),
        (QtGui.QIcon.Mode.Disabled, palette.color(QtGui.QPalette.ColorGroup.Disabled, QtGui.QPalette.ColorRole.ButtonText)),
    )
    for mode, color in icon_colors:
        pixmap = QtGui.QPixmap(32, 32)
        pixmap.fill(QtCore.Qt.GlobalColor.transparent)
        painter = QtGui.QPainter(pixmap)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.setPen(QtGui.QPen(color, 3, QtCore.Qt.PenStyle.SolidLine, QtCore.Qt.PenCapStyle.RoundCap, QtCore.Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(color)
        if action == "connect":
            painter.drawRoundedRect(QtCore.QRectF(8, 8, 16, 12), 2, 2)
            painter.drawLine(12, 4, 12, 8)
            painter.drawLine(20, 4, 20, 8)
            cable = QtGui.QPainterPath(QtCore.QPointF(16, 20))
            cable.cubicTo(16, 28, 25, 28, 25, 22)
            painter.drawPath(cable)
        elif action == "add":
            painter.drawLine(16, 5, 16, 27)
            painter.drawLine(5, 16, 27, 16)
        elif action == "delete":
            painter.drawLine(5, 16, 27, 16)
        elif action == "edit":
            painter.drawPolygon(QtGui.QPolygonF([
                QtCore.QPointF(5, 27), QtCore.QPointF(8, 18), QtCore.QPointF(21, 5),
                QtCore.QPointF(27, 11), QtCore.QPointF(14, 24),
            ]))
            painter.drawLine(19, 7, 25, 13)
        painter.end()
        icon.addPixmap(pixmap, mode)
    return icon


class RemoteClientWindow(QtWidgets.QWidget):
    remote_connection_failed = QtCore.pyqtSignal(str, str, str)
    settings_requested = QtCore.pyqtSignal()

    def __init__(self, client_controller: ClientController, notification_controller: NotificationController,
                 access_request_controller: AccessRequestController, welcome_controller: WelcomeController,
                 messaging_controller: MessagingController, chat_controller: ChatController,
                 administrator_session_id, system_properties_model: SystemPropertiesModel):
        super().__init__()
        self.__systems_model = RemoteSystemsModel()
        self.__system_properties_model = system_properties_model
        self.__controller = client_controller
        self.__notif_controller = notification_controller
        self.__access_request_controller = access_request_controller
        self.__remote_system_to_session_id_map = dict()
        self.__welcome_controller = welcome_controller
        self.__messaging_controller = messaging_controller
        self.__chat_controller = chat_controller
        self.connection_error_dialog = None
        self.remote_connection_failed.connect(self.show_connection_error)

        self.resize(760, 650)
        self.setWindowTitle("Remote Client")

        self.add_system_dialog = AddSystemDialog()
        self.add_system_dialog.add_system_ok.connect(self.add_system_ok)

        self.update_system_dialog = None

        dash_layout = QHBoxLayout()
        dash_layout.setContentsMargins(4, 4, 4, 4)
        dash_layout.setSpacing(4)
        self.setLayout(dash_layout)
        self.systems_sidebar = QtWidgets.QWidget(self)
        self.systems_sidebar.setObjectName("systems_sidebar")
        dash_sidebar_layout = QVBoxLayout(self.systems_sidebar)
        dash_sidebar_layout.setContentsMargins(0, 0, 0, 0)
        dash_layout.addWidget(self.systems_sidebar)

        self.sidebar_toggle_button = QtWidgets.QToolButton(self)
        self.sidebar_toggle_button.setObjectName("sidebar_toggle_button")
        self.sidebar_toggle_button.setArrowType(QtCore.Qt.ArrowType.LeftArrow)
        self.sidebar_toggle_button.setToolTip("Collapse systems list")
        self.sidebar_toggle_button.setAccessibleName("Collapse systems list")
        self.sidebar_toggle_button.clicked.connect(self.toggle_systems_sidebar)
        dash_layout.addWidget(self.sidebar_toggle_button)

        side_layout = QVBoxLayout()
        dash_layout.addLayout(side_layout, 1)

        self.systems_list = QListWidget()
        self.systems_list.setMinimumSize(100, 50)
        self.systems_sidebar.setMaximumWidth(232)
        self.systems_list.setMaximumSize(232, 800)
        dash_sidebar_layout.addWidget(self.systems_list)

        system_actions = QHBoxLayout()
        system_actions.setContentsMargins(0, 0, 0, 0)
        system_actions.setSpacing(2)
        dash_sidebar_layout.addLayout(system_actions)
        self.connect_button = self._create_system_action_button("connect", "Connect")
        system_actions.addWidget(self.connect_button)
        self.connect_button.clicked.connect(self.connect_button_clicked)

        self.add_system_button = self._create_system_action_button("add", "Add System")
        system_actions.addWidget(self.add_system_button)
        self.add_system_button.clicked.connect(self.add_system_button_clicked)

        self.delete_system_button = self._create_system_action_button("delete", "Delete System")
        system_actions.addWidget(self.delete_system_button)
        self.delete_system_button.clicked.connect(self.delete_system_button_clicked)

        self.update_system_button = self._create_system_action_button("edit", "Edit System")
        system_actions.addWidget(self.update_system_button)
        self.update_system_button.clicked.connect(self.update_system_button_clicked)

        self.enable_system_related_buttons(False)
        self.__build_sidebar_sections(dash_sidebar_layout)
        contain_layout(self.systems_sidebar)

        self.tab_widget = CompactTabWidget()
        self.tab_widget.setUsesScrollButtons(True)
        self.tab_widget.setLayoutDirection(QtCore.Qt.LayoutDirection.LeftToRight)
        self.tab_widget.setTabPosition(QtWidgets.QTabWidget.TabPosition.South)
        self.tab_widget.setTabShape(QtWidgets.QTabWidget.TabShape.Rounded)
        self.tab_widget.setObjectName("tab_widget")

        self.search_tab = SearchTab(self.tab_widget, self.__controller, self.__system_properties_model)
        self.system_browser = SystemBrowserTab(self.tab_widget, self.__controller, self.__notif_controller,
                                               self.__access_request_controller, self.__welcome_controller,
                                               self.__messaging_controller, self.__chat_controller)
        self.system_browser.remote_disconnected.connect(self.remote_disconnected)
        if administrator_session_id is not None:
            self.system_browser.add_new_connection(
                "Administrator", administrator_session_id, is_administrator=True)
        self.__system_properties_model.system_properties_model_changed.connect(
            self.update_administrator_tab_name)
        self.update_administrator_tab_name()

        self.tab_widget.setCurrentWidget(self.system_browser)
        side_layout.addWidget(self.tab_widget)
        # The sidebar is the navigation; the tab bars and the button bar stay only as the views' controller.
        self.tab_widget.tabBar().hide()
        self.system_browser.remote_systems_tab_group.tabBar().hide()
        self.system_browser.button_bar.hide()
        self.system_browser.navigation_changed.connect(self.sync_navigation)
        self.tab_widget.currentChanged.connect(self.sync_navigation)
        self.__controller.avatars_model.avatars_changed.connect(self.__refresh_profile_bar)
        self.sync_navigation()

        self.__controller.remote_systems_model.remote_systems_model_changed.connect(self.remote_systems_change)
        self.get_remote_systems()

        self.systems_list.currentItemChanged.connect(self.systems_selection_changed)
        if administrator_session_id is not None:
            session = SessionFactory.instance().get_session(administrator_session_id)
            self.services = ServiceVisibility(session.available_services_model, self)
            for widget, action in (
                    (self.add_system_button, "ADD_ENTRY"),
                    (self.update_system_button, "UPDATE_ENTRY"),
                    (self.delete_system_button, "REMOVE_ENTRY"),
                    (self.systems_list, "GET_ALL_ENTRIES"),
                    (self.connect_button, "GET_ALL_ENTRIES")):
                self.services.bind(widget, ("AddressBookComponent", action))
            self.services.bind(self.search_tab.search_button, ("SixDegreesComponent", "FIND_USER"))
            self.services.bind(self.search_tab.update_search_button,
                               ("SixDegreesComponent", "FIND_USER_RESPONSE"))
            self.services.changed.connect(self.update_search_visibility)
            self.update_search_visibility()

    def _create_system_action_button(self, action, accessible_name):
        button = QtWidgets.QToolButton(self.systems_sidebar)
        button.setIcon(_create_system_action_icon(action, self.palette()))
        button.setIconSize(QtCore.QSize(18, 18))
        button.setFixedSize(26, 26)
        button.setAutoRaise(True)
        button.setToolTip(accessible_name)
        button.setAccessibleName(accessible_name)
        return button

    @pyqtSlot()
    def update_search_visibility(self):
        self.tab_widget.setTabVisible(
            self.tab_widget.indexOf(self.search_tab),
            self.services.allows(("SixDegreesComponent", "FIND_USER")))
        self.sync_navigation()

    @staticmethod
    def __section_header(text):
        label = QtWidgets.QLabel(text.upper())
        font = label.font()
        font.setPointSizeF(max(8.0, font.pointSizeF() * 0.85))
        font.setBold(True)
        label.setFont(font)
        label.setEnabled(False)
        label.setContentsMargins(4, 6, 0, 0)
        return label

    def __build_sidebar_sections(self, layout) -> None:
        self.connections_list = QListWidget()
        self.connections_list.setObjectName("connections_list")
        self.connections_list.setMaximumHeight(110)
        self.connections_list.currentRowChanged.connect(self.__connection_selected)
        layout.insertWidget(0, self.__section_header("Connected"))
        layout.insertWidget(1, self.connections_list)
        layout.insertWidget(2, self.__section_header("Address Book"))

        layout.addWidget(self.__section_header("Current System"))
        self.navigation_list = QListWidget()
        self.navigation_list.setObjectName("navigation_list")
        for title, _label in NAVIGATION_ITEMS:
            self.navigation_list.addItem(title)
        self.navigation_list.addItem(SEARCH_LABEL)
        self.navigation_list.itemClicked.connect(self.__navigation_clicked)
        layout.addWidget(self.navigation_list, 1)

        self.profile_bar = QtWidgets.QWidget()
        self.profile_bar.setObjectName("profile_bar")
        profile_layout = QHBoxLayout(self.profile_bar)
        profile_layout.setContentsMargins(4, 2, 0, 2)
        self.profile_avatar = QtWidgets.QLabel()
        self.profile_avatar.setObjectName("sidebar_avatar")
        self.profile_avatar.setFixedSize(SIDEBAR_AVATAR_SIZE, SIDEBAR_AVATAR_SIZE)
        self.profile_name = QtWidgets.QLabel()
        self.profile_name.setObjectName("sidebar_user_name")
        self.settings_button = QtWidgets.QToolButton()
        self.settings_button.setObjectName("sidebar_settings_button")
        self.settings_button.setText("⚙")
        self.settings_button.setToolTip("Settings")
        self.settings_button.setAccessibleName("Settings")
        self.settings_button.setAutoRaise(True)
        self.settings_button.clicked.connect(self.settings_requested)
        profile_layout.addWidget(self.profile_avatar)
        profile_layout.addWidget(self.profile_name, 1)
        profile_layout.addWidget(self.settings_button)
        layout.addWidget(self.profile_bar)
        self.__avatar_requests = set()

    @pyqtSlot(int)
    def __connection_selected(self, row) -> None:
        tabs = self.system_browser.remote_systems_tab_group
        if 0 <= row < tabs.count() and tabs.currentIndex() != row:
            tabs.setCurrentIndex(row)
        self.tab_widget.setCurrentWidget(self.system_browser)

    def __navigation_clicked(self, item) -> None:
        if not item.flags() & QtCore.Qt.ItemFlag.ItemIsEnabled:
            return
        title = item.text()
        if title == SEARCH_LABEL:
            self.tab_widget.setCurrentWidget(self.search_tab)
            self.sync_navigation()
            return
        label = dict(NAVIGATION_ITEMS)[title]
        self.tab_widget.setCurrentWidget(self.system_browser)
        self.system_browser.button_bar.get_button(label).click()

    def current_remote_tab(self):
        return self.system_browser.remote_systems_tab_group.currentWidget()

    @pyqtSlot()
    def sync_navigation(self) -> None:
        tabs = self.system_browser.remote_systems_tab_group
        current = self.current_remote_tab()
        self.connections_list.blockSignals(True)
        self.connections_list.clear()
        for index in range(tabs.count()):
            tab = tabs.widget(index)
            self.connections_list.addItem("● " + tabs.tabText(index) if not tab.is_administrator
                                          else "◆ " + tabs.tabText(index))
        self.connections_list.setCurrentRow(tabs.currentIndex())
        self.connections_list.blockSignals(False)

        searching = self.tab_widget.currentWidget() is self.search_tab
        selected = None if searching or current is None else current.button_bar_selected_name
        unread = current is not None and current.has_unread_notifications
        for row in range(self.navigation_list.count()):
            item = self.navigation_list.item(row)
            title = item.text()
            if title == SEARCH_LABEL:
                allowed = self.tab_widget.isTabVisible(self.tab_widget.indexOf(self.search_tab))
                item.setHidden(not allowed)
                enabled = allowed
                chosen = searching
            else:
                label = dict(NAVIGATION_ITEMS)[title]
                enabled = current is not None and (
                    not current.is_administrator if label == "Disconnect" else current.can_select_content(label))
                chosen = label == selected
            flags = item.flags()
            item.setFlags(flags | QtCore.Qt.ItemFlag.ItemIsEnabled if enabled
                          else flags & ~QtCore.Qt.ItemFlag.ItemIsEnabled)
            item.setForeground(status_color("attention") if title == "Notifications" and unread and enabled
                               else self.navigation_list.palette().color(QtGui.QPalette.ColorRole.Text))
            if chosen:
                self.navigation_list.blockSignals(True)
                self.navigation_list.setCurrentRow(row)
                self.navigation_list.blockSignals(False)
        self.__refresh_profile_bar()

    def __profile_session(self):
        current = self.current_remote_tab()
        if current is None:
            return None, None
        session = SessionFactory.instance().get_session(current.session_id)
        user_id = getattr(session, "user_id", None)
        return current, (user_id if user_id not in (None, "") else None)

    @pyqtSlot()
    def __refresh_profile_bar(self, _session_id=None) -> None:
        current, user_id = self.__profile_session()
        name = ""
        if current is not None:
            name = (current.remote_system.userName if current.remote_system is not None
                    and current.remote_system.userName else current.name)
        self.profile_name.setText(name)
        encoded = None
        if user_id is not None:
            encoded = self.__controller.avatars_model.get(current.session_id, user_id)
            if current.session_id not in self.__avatar_requests:
                self.__avatar_requests.add(current.session_id)
                try:
                    self.__controller.request_user_avatars(current.session_id, [user_id])
                except (OSError, RuntimeError, ValueError) as error:
                    logger.warning("Unable to request avatar for %s: %s", current.name, error)
        self.profile_avatar.setPixmap(avatar_pixmap(encoded, name, SIDEBAR_AVATAR_SIZE))

    def profile_systems(self):
        """Connected systems on which the signed-in user can change their avatar."""
        tabs = self.system_browser.remote_systems_tab_group
        systems = []
        for index in range(tabs.count()):
            tab = tabs.widget(index)
            session = SessionFactory.instance().get_session(tab.session_id)
            if session is None or getattr(session, "user_id", None) in (None, ""):
                continue
            name = (tab.remote_system.userName if tab.remote_system is not None and tab.remote_system.userName
                    else tab.name)
            systems.append(ProfileSystem(tabs.tabText(index), tab.session_id, name))
        return systems

    @pyqtSlot()
    def update_administrator_tab_name(self):
        properties = self.__system_properties_model.contents
        system_name = properties.get_system_name()[1] if properties is not None else ""
        tabs = self.system_browser.remote_systems_tab_group
        for index in range(tabs.count()):
            tab = tabs.widget(index)
            if tab.is_administrator:
                tabs.setTabText(index, "Administrator: {}".format(system_name))
                break

    @pyqtSlot()
    def toggle_systems_sidebar(self):
        collapsed = self.systems_sidebar.isVisible()
        self.systems_sidebar.setVisible(not collapsed)
        self.sidebar_toggle_button.setArrowType(QtCore.Qt.ArrowType.RightArrow if collapsed else QtCore.Qt.ArrowType.LeftArrow)
        tooltip = "Expand systems list" if collapsed else "Collapse systems list"
        self.sidebar_toggle_button.setToolTip(tooltip)
        self.sidebar_toggle_button.setAccessibleName(tooltip)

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
        if self.systems_list.currentItem() is None or not self.connect_button.isEnabled():
            return

        system_id = self.get_current_system_id()
        system = self.__systems_model[system_id]

        user_id = system.userId
        user_name = system.userName
        password = system.password
        # create an active remote session...
        try:
            host, port = parse_remote_endpoint(system.ipAddress)
            session_id = self.__controller.connect_to_remote(
                host, str(port), user_id, user_name, password,
                lambda connected_session_id: self.new_remote_connected(
                    system.systemName, connected_session_id, system),
                lambda failed_session_id, error: self.remote_connection_failed.emit(
                    failed_session_id, system.systemName, error),
                lambda failed_session_id, error: self.remote_connection_failed.emit(
                    failed_session_id, system.systemName, error))
        except Exception as error:
            details = "{0}: {1}".format(type(error).__name__, error)
            self.show_connection_error("", system.systemName, details)
            return
        self.__remote_system_to_session_id_map[system_id] = session_id
        self.systems_selection_changed()

    @pyqtSlot(str, str, str)
    def show_connection_error(self, session_id, system_name, details):
        if session_id:
            if SessionFactory.instance().get_session(session_id) is None:
                return
            self.system_browser.remove_remote_connection(session_id)
            self.__controller.discard_remote_session(session_id)
            self.__remote_system_to_session_id_map = {
                system_id: mapped_session_id
                for system_id, mapped_session_id in self.__remote_system_to_session_id_map.items()
                if mapped_session_id != session_id
            }
            self.systems_selection_changed()

        if self.connection_error_dialog is not None:
            self.connection_error_dialog.close()

        dialog = QtWidgets.QDialog(self)
        dialog.setWindowFlags(QtCore.Qt.WindowType.Dialog | QtCore.Qt.WindowType.WindowTitleHint | QtCore.Qt.WindowType.WindowCloseButtonHint)
        dialog.setWindowTitle("Connection Failed")
        dialog.setMinimumWidth(420)
        dialog_layout = QVBoxLayout(dialog)

        summary_label = QtWidgets.QLabel("Unable to connect to {0}.".format(system_name), dialog)
        summary_label.setObjectName("connection_error_summary")
        summary_label.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        summary_label.setWordWrap(True)
        dialog_layout.addWidget(summary_label)

        details_label = QtWidgets.QLabel(details, dialog)
        details_label.setObjectName("connection_error_details")
        details_label.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        details_label.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        details_label.setWordWrap(True)
        dialog_layout.addWidget(details_label)

        self.connection_error_dialog = dialog
        dialog.show()

    @pyqtSlot()
    def new_remote_connected(self, name, session_id, system=None):
        if system is None:
            system_id = next((sid for sid, sess_id in self.__remote_system_to_session_id_map.items()
                              if sess_id == session_id), None)
            system = self.__systems_model.get(system_id) if system_id is not None else None
        session = SessionFactory.instance().get_session(session_id)
        if session is None or not session.network_status_model.connected:
            return
        self.system_browser.add_new_connection(name, session_id, system)
        self.tab_widget.setCurrentWidget(self.system_browser)
        self.systems_selection_changed()

    @pyqtSlot(str)
    def remote_disconnected(self, session_id):
        self.__remote_system_to_session_id_map = {
            system_id: mapped for system_id, mapped in self.__remote_system_to_session_id_map.items()
            if mapped != session_id}
        self.systems_selection_changed()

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
        selected_id = self.get_current_system_id()
        self.systems_list.clear()
        self.__systems_model = self.__controller.remote_systems_model.contents
        if self.__systems_model is None:
            return

        for system_id in self.__systems_model:
            system = self.__systems_model[system_id]
            self.systems_list.addItem(system_id + ": " + system.systemName)

        if selected_id and self.systems_list.count():
            row = next((index for index in range(self.systems_list.count())
                        if self.systems_list.item(index).text().split(": ")[0] == selected_id), 0)
            self.systems_list.setCurrentRow(row)
        self.systems_selection_changed()

    def systems_selection_changed(self):
        selected = self.systems_list.currentItem() is not None
        self.enable_system_related_buttons(selected)
        self.connect_button.setEnabled(
            selected and self.get_current_system_id() not in self.__remote_system_to_session_id_map)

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
