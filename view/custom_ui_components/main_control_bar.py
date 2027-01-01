# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import logging

from PyQt6 import QtCore, QtWidgets, QtGui, sip
from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout

from controller.services.messaging.Protocol import ProtocolFramingError
from utils.about_dialog import add_about_menu
from utils.byte_size import format_byte_size
from utils.utilities import decode_and_parse
from utils.color_scheme import status_color
from view.custom_ui_components.admin.admin_main_ui import UiAdminWindow
from view.custom_ui_components.admin.welcome_editor import WelcomeEditWindow
from view.custom_ui_components.network_messages.network_message_viewer import NetworkMessageViewer
from view.custom_ui_components.notifications.notification_widget import NotificationsDash
from view.custom_ui_components.remote_client.remote_client_widget import RemoteClientWindow
from view.custom_ui_components.rocket_illustration import RocketIllustrationWidget
from view.custom_ui_components.startup_progress import StartupProgress
from view.custom_ui_components.admin.admin_host_window import AdminHostWindow
from view.custom_ui_components.status_ribbon import StatusRibbon
from view.dialog.settings_window import SettingsWindow
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout
from utils.bounded_log import DEFAULT_LOG_SIZE_BYTES, tail_text_to_bytes
from utils.version import UI_VERSION
from config import DEFAULT_CONFIG_PATH

logger = logging.getLogger(__name__)


class UiMainWindow(QtCore.QObject):

    def __init__(self, main_window, context, message_container,
                 max_log_size_bytes=DEFAULT_LOG_SIZE_BYTES, config_path=DEFAULT_CONFIG_PATH):
        super().__init__(main_window)
        self.__config_path = config_path
        self.__context = context
        self.__message_container = message_container
        self.max_log_size_bytes = max_log_size_bytes
        self._application_log_size_bytes = 0
        self.__session = context.get_local_session()
        self.__controller = context.get_controller("main_controller")
        self.__notif_controller = self.__context.get_controller("notification_controller")
        self.__event_controller = self.__context.get_controller("event_controller")
        self.__access_request_controller = self.__context.get_controller("access_request_controller")
        self.__admin_controller = self.__context.get_controller("admin_controller")
        self.__client_controller = self.__context.get_controller("client_controller")
        self.__event_controller.add_event_listener("NOTIFICATIONS", self.received_notification_event)
        self.__welcome_controller = self.__context.get_controller("welcome_controller")
        self.__messaging_controller = self.__context.get_controller("messaging_controller")
        self.__chat_controller = self.__context.get_controller("chat_controller")

        self.skip_network_timer = False
        self.admin_window = None
        self.client_window = None
        self.access_request_form = None
        self.message_viewer = None

        main_window.setObjectName("MainWindow")
        main_window.setMinimumSize(900, 620)
        available = QtWidgets.QApplication.primaryScreen().availableGeometry()
        main_window.resize(min(1280, available.width()), min(860, available.height()))
        main_window.setWindowOpacity(1.0)
        main_window.setWindowTitle("SubSpace")
        main_window.setUnifiedTitleAndToolBarOnMac(True)
        self.about_action = add_about_menu(main_window, "SubSpace", UI_VERSION,
                                           "Desktop client for SubSpace community servers.")

        self.centralwidget = QtWidgets.QWidget(main_window)
        self.centralwidget.setObjectName("centralwidget")
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(0, 0, 0, 0)
        self.centralwidget.setLayout(main_layout)
        self.main_layout = main_layout

        # Status & notifications live in a companion window opened from the toolbar.
        self.status_window = QtWidgets.QDialog(main_window)
        self.status_window.setObjectName("status_window")
        self.status_window.setWindowTitle("Status & Notifications")
        self.status_window.setModal(False)
        self.status_window.resize(860, 720)
        status_window_layout = QVBoxLayout(self.status_window)
        self.status_splitter = QtWidgets.QSplitter(QtCore.Qt.Orientation.Vertical, self.status_window)
        self.status_splitter.setObjectName("status_splitter")
        self.status_splitter.setProperty("rememberPosition", True)
        self.status_splitter.setChildrenCollapsible(False)
        status_window_layout.addWidget(self.status_splitter)
        self.main_panel = self.create_section("main_panel")
        self.notifications_panel = self.create_section("notifications_panel")
        self.status_splitter.addWidget(self.main_panel)
        self.status_splitter.addWidget(self.notifications_panel)
        self.status_splitter.setSizes([480, 240])

        controls_layout = QHBoxLayout()
        self.main_panel.layout().addLayout(controls_layout)

        notification_header = QHBoxLayout()
        self.notification_indicator = QtWidgets.QLabel(self.notifications_panel)
        notification_header.addWidget(self.notification_indicator)
        notification_header.addStretch()
        self.refresh_notifications_button = QtWidgets.QToolButton(self.notifications_panel)
        self.refresh_notifications_button.setObjectName("refresh_notifications_button")
        self.refresh_notifications_button.setIcon(
            self.refresh_notifications_button.style().standardIcon(QtWidgets.QStyle.StandardPixmap.SP_BrowserReload))
        self.refresh_notifications_button.setIconSize(QtCore.QSize(18, 18))
        self.refresh_notifications_button.setFixedSize(26, 26)
        self.refresh_notifications_button.setToolTip("Refresh notifications")
        self.refresh_notifications_button.setAccessibleName("Refresh notifications")
        self.refresh_notifications_button.setAutoRaise(True)
        self.notifications_panel.layout().addLayout(notification_header)
        self.__notification_default_color = None

        self.notif_window = NotificationsDash(
            self.__session.id, self.__notif_controller, self.notifications_panel,
            refresh_button=self.refresh_notifications_button)
        self.refresh_notifications_button.clicked.connect(self.notif_on_click)
        self.notifications_panel.layout().addWidget(self.notif_window)
        self.notif_window.notif_list.itemClicked.connect(self.clear_notification_indicator)

        self.messages_button = QtWidgets.QPushButton(self.centralwidget)
        self.messages_button.setText("Network Messages")
        self.messages_button.setSizePolicy(QtWidgets.QSizePolicy.Policy.Maximum, QtWidgets.QSizePolicy.Policy.Fixed)
        self.messages_button.clicked.connect(self.messages_on_click)

        content_layout = QVBoxLayout()
        content_layout.setContentsMargins(0, 0, 0, 0)
        self.main_panel.layout().addLayout(content_layout, 1)

        # Connections, totals, transfers, and maintenance occupy four columns; the database
        # line spans the full panel width below so the long path gets as much room as possible.
        self.system_status_panel = QtWidgets.QWidget(self.centralwidget)
        self.system_status_panel.setObjectName("system_status_panel")
        self.system_status_panel.setSizePolicy(QtWidgets.QSizePolicy.Policy.Preferred, QtWidgets.QSizePolicy.Policy.Fixed)
        status_layout = QtWidgets.QGridLayout(self.system_status_panel)
        status_layout.setContentsMargins(0, 0, 0, 0)
        status_layout.setHorizontalSpacing(10)
        status_layout.setVerticalSpacing(2)
        status_layout.setColumnMinimumWidth(2, 14)
        status_layout.setColumnMinimumWidth(5, 14)
        status_layout.setColumnMinimumWidth(8, 14)
        status_layout.setColumnStretch(9, 1)
        self.connected_users_value = QtWidgets.QLabel("0", self.system_status_panel)
        self.logged_in_users_value = QtWidgets.QLabel("0", self.system_status_panel)
        self.not_logged_in_users_value = QtWidgets.QLabel("0", self.system_status_panel)
        self.server_version_value = QtWidgets.QLabel(self.system_status_panel)
        self.server_version_value.setObjectName("server_version_value")
        self.total_users_value = QtWidgets.QLabel(self.system_status_panel)
        self.total_messages_value = QtWidgets.QLabel(self.system_status_panel)
        self.total_chat_rooms_value = QtWidgets.QLabel(self.system_status_panel)
        self.total_files_value = QtWidgets.QLabel(self.system_status_panel)
        self.uploads_today_value = QtWidgets.QLabel(self.system_status_panel)
        self.downloads_today_value = QtWidgets.QLabel(self.system_status_panel)
        status_columns = (
            (("Connected", self.connected_users_value),
             ("Logged in", self.logged_in_users_value),
             ("Not logged in", self.not_logged_in_users_value)),
            (("Total users", self.total_users_value),
             ("Total messages", self.total_messages_value),
             ("Total chat rooms", self.total_chat_rooms_value),
             ("Total files", self.total_files_value)),
            (("Uploads today", self.uploads_today_value),
             ("Downloads today", self.downloads_today_value),
             # Third row of the shortest column so the panel height (and the dashboard layout) is unchanged.
             ("Server version", self.server_version_value)))
        status_labels = []
        for column, metrics in zip((0, 3, 6), status_columns):
            for row, (title, value) in enumerate(metrics):
                label = QtWidgets.QLabel(title, self.system_status_panel)
                status_labels.append(label)
                self.__style_status_value(value)
                value.setAlignment(QtCore.Qt.AlignmentFlag.AlignRight | QtCore.Qt.AlignmentFlag.AlignVCenter)
                status_layout.addWidget(label, row, column)
                status_layout.addWidget(value, row, column + 1)
        self.system_status_panel.hide()

        self.database_status_panel = QtWidgets.QWidget(self.centralwidget)
        self.database_status_panel.setObjectName("database_status_panel")
        self.database_status_panel.setSizePolicy(QtWidgets.QSizePolicy.Policy.Preferred, QtWidgets.QSizePolicy.Policy.Fixed)
        database_layout = QHBoxLayout(self.database_status_panel)
        database_layout.setContentsMargins(0, 0, 0, 0)
        database_layout.setSpacing(10)
        database_size_label = QtWidgets.QLabel("Database size", self.database_status_panel)
        self.database_size_value = QtWidgets.QLabel(self.database_status_panel)
        self.__style_status_value(self.database_size_value)
        database_path_label = QtWidgets.QLabel("Path", self.database_status_panel)
        status_labels.extend((database_size_label, database_path_label))
        # A read-only line edit keeps long paths on one line while still allowing the full value to be copied.
        self.database_path_value = QtWidgets.QLineEdit(self.database_status_panel)
        self.database_path_value.setObjectName("database_path_value")
        self.database_path_value.setReadOnly(True)
        self.database_path_value.setFrame(False)
        self.database_path_value.setMinimumWidth(80)
        self.database_path_value.setTextMargins(0, 0, 0, 0)
        self.database_path_value.setStyleSheet(
            "QLineEdit#database_path_value { background: transparent; padding: 0px; }")
        database_layout.addWidget(database_size_label)
        database_layout.addWidget(self.database_size_value)
        database_layout.addSpacing(4)
        database_layout.addWidget(database_path_label)
        database_layout.addWidget(self.database_path_value, 1)
        self.database_status_panel.hide()
        # Captions keep their full text; the first column shares one width so "Database size" lines up above.
        for label in status_labels:
            label.setMinimumWidth(label.sizeHint().width())
        label_width = max(label.sizeHint().width() for label in (
            *status_labels[:3], database_size_label))
        for label in (*status_labels[:3], database_size_label):
            label.setMinimumWidth(label_width)

        status_area = QVBoxLayout()
        status_area.setContentsMargins(0, 0, 0, 0)
        status_area.setSpacing(6)
        status_area.addWidget(self.messages_button)
        self.system_status_scroll = QtWidgets.QScrollArea(self.centralwidget)
        self.system_status_scroll.setWidgetResizable(True)
        self.system_status_scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        self.system_status_scroll.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.system_status_scroll.setWidget(self.system_status_panel)
        self.system_status_scroll.hide()
        status_area.addWidget(self.system_status_scroll)
        status_area.addStretch()
        controls_layout.addLayout(status_area, 1)
        content_layout.addWidget(self.database_status_panel)

        self.compact_panel = QtWidgets.QWidget(self.system_status_panel)
        self.compact_panel.setObjectName("compact_panel")
        compact_layout = QVBoxLayout(self.compact_panel)
        compact_layout.setContentsMargins(0, 0, 0, 0)
        compact_layout.setSpacing(2)
        compact_controls = ButtonFlowLayout()
        self.compact_button = QtWidgets.QPushButton("Compact Database", self.compact_panel)
        self.compact_button.setObjectName("compact_database_button")
        self.compact_panel.setMinimumWidth(self.compact_button.sizeHint().width())
        self.compact_button.setToolTip(
            "Remove chat rooms with no messages in {} days (empty rooms use creation time).".format(
                self.__controller.chat_room_retention_days))
        self.compact_button.clicked.connect(self.compact_database)
        compact_controls.addWidget(self.compact_button)
        compact_layout.addLayout(compact_controls)
        self.last_compact_value = QtWidgets.QLabel(self.compact_panel)
        self.last_compact_value.setObjectName("last_compact_value")
        self.last_compact_value.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.last_compact_value.setWordWrap(True)
        self.last_compact_value.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        compact_layout.addWidget(self.last_compact_value)
        self.compact_status = QtWidgets.QLabel(self.compact_panel)
        self.compact_status.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.compact_status.setWordWrap(True)
        compact_layout.addWidget(self.compact_status)
        compact_layout.addStretch()
        status_layout.addWidget(self.compact_panel, 0, 9, 4, 1)
        self.__controller.compact_completed.connect(self.compact_completed)
        self.__session.available_services_model.available_services_model_changed.connect(self.update_compact_controls)
        self.__session.available_services_model.available_services_model_changed.connect(self.update_admin_access)
        self.update_compact_controls()
        self.update_last_compact()

        log_header_layout = QHBoxLayout()
        log_header_layout.setContentsMargins(0, 0, 0, 0)
        log_header_layout.addWidget(QtWidgets.QLabel("Application log", self.centralwidget))
        log_header_layout.addStretch()
        self.log_toggle_button = QtWidgets.QToolButton(self.centralwidget)
        self.log_toggle_button.setObjectName("log_toggle_button")
        self.log_toggle_button.setToolTip("Collapse application log")
        self.log_toggle_button.setArrowType(QtCore.Qt.ArrowType.DownArrow)
        self.log_toggle_button.clicked.connect(self.toggle_application_log)
        log_header_layout.addWidget(self.log_toggle_button)
        content_layout.addLayout(log_header_layout)

        self.application_log = QtWidgets.QPlainTextEdit(self.centralwidget)
        self.application_log.setObjectName("application_log")
        self.application_log.setStyleSheet("""
            QPlainTextEdit#application_log {
                border: 1px solid palette(mid);
                border-radius: 7px;
            }
        """)
        self.application_log.setReadOnly(True)
        self.application_log.document().setMaximumBlockCount(1000)
        self.application_log.setPlaceholderText("Application log")
        self.application_log.setMinimumSize(200, 50)
        content_layout.addWidget(self.application_log, 1)

        self.rocket_illustration = RocketIllustrationWidget(self.centralwidget)
        controls_layout.addWidget(self.rocket_illustration, 0, QtCore.Qt.AlignmentFlag.AlignTop)

        self.client_placeholder = QtWidgets.QLabel("Connect to load the client.", self.centralwidget)
        self.client_placeholder.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        main_layout.addWidget(self.client_placeholder, 1)
        self.centralwidget.setEnabled(False)
        self.notifications_panel.setEnabled(False)
        self.settings_window = None
        self.admin_host = None

        main_window.setCentralWidget(self.centralwidget)
        self.__build_toolbar(main_window)
        self.ribbon = StatusRibbon()
        self.ribbon.restore_requested.connect(self.restore_from_ribbon)
        main_window.destroyed.connect(self.ribbon.deleteLater)

        self.statusbar = QtWidgets.QStatusBar(main_window)
        self.statusbar.setObjectName("statusbar")
        self.statusbar.showMessage("Phase: not connected")
        main_window.setStatusBar(self.statusbar)

        self.system_status_refresh_timer = QtCore.QTimer(self)
        self.system_status_refresh_timer.setInterval(context.system_status_refresh_interval_ms)
        self.system_status_refresh_timer.timeout.connect(self.__controller.request_system_status)

        QtCore.QMetaObject.connectSlotsByName(main_window)
        self.__controller.network_status_model.network_status_model_changed.connect(self.connected_status_change)
        self.__controller.system_status_model.system_status_model_changed.connect(self.system_status_change)
        self.__session.remote_system_connection_failed.connect(self.connection_failed)
        self.__session.server_version_incompatible.connect(self.show_version_incompatible)
        self.version_incompatible_dialog = None
        self.update_main_panel_size()
        self.__startup_connection_pending = True
        self.startup_connection_timer = QtCore.QTimer(self)
        self.startup_connection_timer.setSingleShot(True)
        self.startup_connection_timer.timeout.connect(self.connect_to_server)
        main_window.installEventFilter(self)

    def eventFilter(self, watched, event):
        if watched is self.parent():
            if event.type() == QtCore.QEvent.Type.Show and self.__startup_connection_pending:
                self.__startup_connection_pending = False
                self.startup_connection_timer.start(0)
            elif event.type() == QtCore.QEvent.Type.WindowStateChange:
                self.changed_window_state(watched)
        return False

    def start(self):
        if hasattr(self, "startup_progress"):
            return
        self.__startup_connection_pending = False
        self.startup_connection_timer.stop()
        self.startup_progress = StartupProgress(self.parent(), self, self.__context)
        self.startup_progress.show()

    @staticmethod
    def create_section(name):
        section = QtWidgets.QWidget()
        section.setObjectName(name)
        layout = QVBoxLayout(section)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(6)
        return section

    def __build_toolbar(self, main_window):
        self.toolbar = QtWidgets.QToolBar("Main", main_window)
        self.toolbar.setObjectName("main_toolbar")
        self.toolbar.setMovable(False)
        self.toolbar.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextOnly)
        main_window.addToolBar(QtCore.Qt.ToolBarArea.TopToolBarArea, self.toolbar)
        self.status_action = self.toolbar.addAction("Status && Notifications")
        self.status_action.triggered.connect(self.show_status_window)
        spacer = QtWidgets.QWidget(self.toolbar)
        spacer.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Preferred)
        self.toolbar.addWidget(spacer)
        self.admin_action = self.toolbar.addAction("Manage System…")
        self.admin_action.setVisible(False)
        self.admin_action.triggered.connect(self.show_admin_window)
        self.settings_action = self.toolbar.addAction("Settings…")
        self.settings_action.setShortcut(QtGui.QKeySequence(QtGui.QKeySequence.StandardKey.Preferences))
        self.settings_action.setMenuRole(QtGui.QAction.MenuRole.PreferencesRole)
        self.settings_action.triggered.connect(self.show_settings_window)

    def show_status_window(self):
        self.status_window.show()
        self.status_window.raise_()
        self.status_window.activateWindow()

    def show_settings_window(self):
        if self.settings_window is None:
            self.settings_window = SettingsWindow(
                self.__client_controller,
                lambda: self.client_window.profile_systems() if self.client_window is not None else [],
                self.__config_path)
        self.settings_window.show()
        self.settings_window.raise_()
        self.settings_window.activateWindow()

    def show_admin_window(self):
        if self.admin_host is None or not self.admin_action.isVisible():
            return
        self.admin_host.show()
        self.admin_host.raise_()
        self.admin_host.activateWindow()
        self.admin_window.tab_widget.setFocus()

    def update_admin_access(self):
        actions = {(service.get("componentName"), service.get("targetAction")) for service in
                   self.__session.available_services_model.contents.get("availableServices", [])}
        allowed = self.__controller.network_status_model.connected and (
            "AdminComponent", "SET_PROPERTIES_BY_ID") in actions
        self.admin_action.setVisible(allowed)
        if not allowed and self.admin_host is not None:
            self.admin_host.hide()

    def changed_window_state(self, main_window):
        if main_window.isMinimized():
            self.ribbon.show_ribbon()
        else:
            self.ribbon.hide_ribbon()

    @QtCore.pyqtSlot()
    def restore_from_ribbon(self):
        main_window = self.parent()
        main_window.setWindowState(main_window.windowState() & ~QtCore.Qt.WindowState.WindowMinimized)
        main_window.showNormal()
        main_window.raise_()
        main_window.activateWindow()
        self.ribbon.hide_ribbon()

    MAX_LOG_LINE_CHARS = 2000

    @staticmethod
    def truncate_log_text(text: str, limit: int = MAX_LOG_LINE_CHARS) -> str:
        # QPlainTextEdit layout cost grows super-linearly with line length; a single
        # 600 KB line (e.g. a printed base64 payload) freezes the GUI for several seconds.
        if len(text) <= limit:
            return text
        lines = text.split("\n")
        return "\n".join(line if len(line) <= limit
                         else f"{line[:limit]}... [{len(line) - limit:,} more characters truncated]"
                         for line in lines)

    @QtCore.pyqtSlot(str)
    def append_log_text(self, text):
        text = self.truncate_log_text(text)
        cursor = self.application_log.textCursor()
        cursor.movePosition(QtGui.QTextCursor.MoveOperation.End)
        cursor.insertText(text)
        self._application_log_size_bytes += len(text.encode("utf-8"))
        if self._application_log_size_bytes > self.max_log_size_bytes:
            retained = tail_text_to_bytes(
                self.application_log.toPlainText(), max(1, self.max_log_size_bytes * 4 // 5))
            self.application_log.setPlainText(retained)
            self._application_log_size_bytes = len(retained.encode("utf-8"))
            cursor = self.application_log.textCursor()
            cursor.movePosition(QtGui.QTextCursor.MoveOperation.End)
        self.application_log.setTextCursor(cursor)
        self.application_log.ensureCursorVisible()

    @QtCore.pyqtSlot()
    def toggle_application_log(self):
        should_show = self.application_log.isHidden()
        self.application_log.setVisible(should_show)
        self.log_toggle_button.setArrowType(QtCore.Qt.ArrowType.DownArrow if should_show else QtCore.Qt.ArrowType.RightArrow)
        self.log_toggle_button.setToolTip(
            "Collapse application log" if should_show else "Expand application log")
        self.update_main_panel_size()

    @staticmethod
    def __style_status_value(value):
        font = value.font()
        font.setBold(True)
        value.setFont(font)
        value.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)

    def update_main_panel_size(self):
        self.system_status_scroll.setMinimumHeight(
            self.system_status_panel.sizeHint().height()
            + self.system_status_scroll.horizontalScrollBar().sizeHint().height())
        self.main_panel.layout().activate()
        self.main_panel.setMinimumHeight(self.main_panel.minimumSizeHint().height())
        # Never let the splitter squeeze the status panel narrower than its status columns.
        self.main_panel.setMinimumWidth(max(280, self.main_panel.layout().minimumSize().width()))
        self.status_splitter.refresh()

    @QtCore.pyqtSlot()
    def system_status_change(self):
        status = self.__controller.system_status_model.contents
        self.connected_users_value.setText(str(status.get("connectedUsers", 0)))
        self.logged_in_users_value.setText(str(status.get("loggedInUsers", 0)))
        self.not_logged_in_users_value.setText(str(status.get("notLoggedInUsers", 0)))
        unavailable = "Unavailable"
        self.server_version_value.setText(self.__controller.server_version or unavailable)
        for key, value in (("totalUsers", self.total_users_value),
                           ("totalMessages", self.total_messages_value),
                           ("totalChatRooms", self.total_chat_rooms_value),
                           ("totalFiles", self.total_files_value),
                           ("uploadsToday", self.uploads_today_value),
                           ("downloadsToday", self.downloads_today_value)):
            count = status.get(key)
            value.setText(unavailable if count is None else str(count))
        self.database_size_value.setText(format_byte_size(status.get("databaseSizeBytes")) or unavailable)
        path = status.get("databasePath")
        self.database_path_value.setText(path or unavailable)
        self.database_path_value.setToolTip(path or "")
        self.database_path_value.setCursorPosition(0)
        self.system_status_panel.show()
        self.system_status_scroll.show()
        self.database_status_panel.show()
        self.ribbon.show_status(status)
        self.update_main_panel_size()

    def connected_status_change(self, _=None):
        # During teardown, delayed network-state signals can arrive after widgets are deleted.
        if sip.isdeleted(self.statusbar):
            return
        connected = self.__controller.network_status_model.connected
        self.update_compact_controls()
        self.statusbar.showMessage("Phase: connected" if connected else "Phase: not connected")
        for panel in (self.centralwidget, self.notifications_panel):
            panel.setEnabled(connected)
        self.ribbon.set_connected(connected)
        if connected:
            self.client_on_click()
            self.admin_on_click()
            self.update_admin_access()
            self.__notif_controller.request_notifications(self.__session.id, self.__session.user_id)
            self.__controller.request_system_status()
            self.system_status_refresh_timer.start()
        else:
            self.system_status_refresh_timer.stop()
            self.system_status_panel.hide()
            self.system_status_scroll.hide()
            self.database_status_panel.hide()
            self.ribbon.clear_status()
            self.update_admin_access()
            self.update_main_panel_size()

    def update_compact_controls(self):
        actions = {service.get("targetAction") for service in
                   self.__session.available_services_model.contents.get("availableServices", [])
                   if service.get("componentName") == "AdminComponent"}
        self.compact_button.setEnabled(
            self.__controller.network_status_model.connected
            and not self.__controller.compact_pending and "COMPACT_DATABASE" in actions)

    def update_last_compact(self):
        timestamp = self.__controller.last_compact
        date = QtCore.QDateTime.fromString(timestamp, QtCore.Qt.DateFormat.ISODate)
        text = date.toLocalTime().toString("yyyy-MM-dd HH:mm:ss") if date.isValid() else "Never"
        self.last_compact_value.setText("Last compact: " + text)

    def compact_database(self):
        days = self.__controller.chat_room_retention_days
        answer = QtWidgets.QMessageBox.question(
            self.parent(), "Compact Database",
            "Permanently delete chat rooms with no messages in {} days, including their messages, "
            "memberships and invitations? Empty rooms use their creation date.".format(days),
            QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No, QtWidgets.QMessageBox.StandardButton.No)
        if answer != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        self.compact_status.setText("Compacting database...")
        self.__controller.compact_database()
        self.update_compact_controls()

    @QtCore.pyqtSlot(bool, str)
    def compact_completed(self, success, message):
        self.compact_status.setText(message)
        self.update_last_compact()
        self.update_compact_controls()
        self.update_main_panel_size()

    def received_notification_event(self, payload_dict):
        if payload_dict is not None:
            notifications_container = decode_and_parse(payload_dict["data"])

            if len(notifications_container["notifications"]) == 0:
                return

            palette = QtGui.QPalette(self.notification_indicator.palette())
            if self.__notification_default_color is None:
                self.__notification_default_color = palette.color(QtGui.QPalette.ColorRole.WindowText)
            palette.setColor(QtGui.QPalette.ColorRole.WindowText, status_color("attention"))
            self.notification_indicator.setPalette(palette)
            self.notification_indicator.setText("New notifications")
            self.status_action.setText("Status && Notifications ●")
            self.__notif_controller.receive_events(self.__session.id, payload_dict)

    def connect_to_server(self):
        try:
            self.__controller.connect_to_subspace()
        except (OSError, ValueError, TypeError, ProtocolFramingError) as error:
            self.connection_failed(str(error))

    @QtCore.pyqtSlot(str)
    def connection_failed(self, error):
        self.__session.disconnect()
        self.connected_status_change()
        message = "Connection failed: {}. Check the server and connection settings, then restart the UI.".format(error)
        self.statusbar.showMessage(message)
        self.append_log_text(message + "\n")

    @QtCore.pyqtSlot(str)
    def show_version_incompatible(self, message):
        if self.version_incompatible_dialog is not None:
            self.version_incompatible_dialog.close()
        dialog = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Icon.Critical, "Incompatible Server Version", message,
                                       QtWidgets.QMessageBox.StandardButton.Ok, self.parent())
        dialog.setObjectName("version_incompatible_dialog")
        dialog.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        self.version_incompatible_dialog = dialog
        dialog.show()

    def client_on_click(self):
        if self.client_window is None:
            self.client_window = RemoteClientWindow(self.__client_controller, self.__notif_controller,
                                                    self.__access_request_controller, self.__welcome_controller,
                                                    self.__messaging_controller, self.__chat_controller,
                                                    administrator_session_id=self.__session.id,
                                                    system_properties_model=self.__admin_controller.system_props_model)
            self.client_window.settings_requested.connect(self.show_settings_window)
            if self.__admin_controller.system_props_model.contents is None:
                self.__admin_controller.get_system_properties()
            self.main_layout.removeWidget(self.client_placeholder)
            self.client_placeholder.hide()
            self.main_layout.addWidget(self.client_window, 1)
        self.__client_controller.get_all_remote_systems()
        self.client_window.show()
        self.client_window.tab_widget.setFocus()

    def admin_on_click(self):
        if self.admin_window is None:
            self.admin_window = UiAdminWindow(self.__admin_controller,
                                              WelcomeEditWindow(self.__session.id, self.__welcome_controller))
            self.admin_host = AdminHostWindow(self.admin_window)
        else:
            self.admin_window.user_roles_tab.reload_accepted_role()

    def clear_notification_indicator(self, _=None):
        if self.__notification_default_color is not None:
            palette = QtGui.QPalette(self.notification_indicator.palette())
            palette.setColor(QtGui.QPalette.ColorRole.WindowText, self.__notification_default_color)
            self.notification_indicator.setPalette(palette)
        self.notification_indicator.clear()
        self.status_action.setText("Status && Notifications")

    def notif_on_click(self):
        self.clear_notification_indicator()
        self.__notif_controller.request_notifications(self.__session.id, self.__session.user_id)
        self.notif_window.show()
        self.notif_window.notif_list.setFocus()

    def messages_on_click(self):
        if self.message_viewer is None:
            self.message_viewer = NetworkMessageViewer(self.__message_container, skip_timer=self.skip_network_timer)
        self.message_viewer.show()
