from time import sleep

from PyQt5 import QtCore, QtWidgets, QtGui
from PyQt5.QtWidgets import QHBoxLayout, QVBoxLayout

from controller.services.messaging.Protocol import ProtocolFramingError
from utils.utilities import decode_and_parse
from view.custom_ui_components.admin.admin_main_ui import UiAdminWindow
from view.custom_ui_components.admin.welcome_editor import WelcomeEditWindow
from view.custom_ui_components.network_messages.network_message_viewer import NetworkMessageViewer
from view.custom_ui_components.notifications.notification_widget import NotificationsDash
from view.custom_ui_components.remote_client.remote_client_widget import RemoteClientWindow
from view.custom_ui_components.rocket_illustration import RocketIllustrationWidget


class UiMainWindow(QtCore.QObject):

    def __init__(self, main_window, context, message_container):
        super().__init__(main_window)
        self.__context = context
        self.__message_container = message_container
        self.__session = context.get_local_session()
        self.__controller = context.get_controller("main_controller")
        self.__notif_controller = self.__context.get_controller("notification_controller")
        self.__event_controller = self.__context.get_controller("event_controller")
        self.__access_request_controller = self.__context.get_controller("access_request_controller")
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
        main_window.setFixedSize(900, 360)
        main_window.setWindowOpacity(1.0)
        main_window.setWindowTitle("Sub-Space")

        self.centralwidget = QtWidgets.QWidget(main_window)
        self.centralwidget.setObjectName("centralwidget")
        main_layout = QHBoxLayout()
        self.centralwidget.setLayout(main_layout)

        button_layout = QVBoxLayout()
        button_layout.setAlignment(QtCore.Qt.AlignTop)
        button_layout.setSpacing(4)
        main_layout.addLayout(button_layout)

        self.shutdown_button = QtWidgets.QPushButton(self.centralwidget)
        button_layout.addWidget(self.shutdown_button)
        self.shutdown_button.setObjectName("shutdown_button")
        self.shutdown_button.clicked.connect(self.shutdown_on_click)
        self.shutdown_button.setText("Shutdown")

        self.connect_button = QtWidgets.QPushButton(self.centralwidget)
        button_layout.addWidget(self.connect_button)
        self.connect_button.setObjectName("connect_button")
        self.connect_button.clicked.connect(self.connect_on_click)
        self.connect_button.setText("Connect")

        self.client_button = QtWidgets.QPushButton(self.centralwidget)
        button_layout.addWidget(self.client_button)
        self.client_button.setObjectName("client_button")
        self.client_button.clicked.connect(self.client_on_click)
        self.client_button.setText("Client")

        self.admin_button = QtWidgets.QPushButton(self.centralwidget)
        button_layout.addWidget(self.admin_button)
        self.admin_button.setObjectName("admin_button")
        self.admin_button.clicked.connect(self.admin_on_click)
        self.admin_button.setText("Admin")

        self.notification_button = QtWidgets.QPushButton(self.centralwidget)
        button_layout.addWidget(self.notification_button)
        self.notification_button.setObjectName("notification_button")
        self.notification_button.clicked.connect(self.notif_on_click)
        self.notification_button.setText("Notifications")
        self.__notification_default_color = None

        self.notif_window = NotificationsDash(self.__session.id, self.__notif_controller)

        self.messages_button = QtWidgets.QPushButton(self.centralwidget)
        button_layout.addWidget(self.messages_button)
        self.messages_button.setText("Network Messages")
        self.messages_button.clicked.connect(self.messages_on_click)

        content_layout = QVBoxLayout()
        content_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addLayout(content_layout, 1)

        self.system_status_panel = QtWidgets.QGroupBox("System Status", self.centralwidget)
        self.system_status_panel.setObjectName("system_status_panel")
        self.system_status_panel.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        status_layout = QtWidgets.QFormLayout(self.system_status_panel)
        status_layout.setContentsMargins(8, 6, 8, 6)
        self.connected_users_value = QtWidgets.QLabel("0", self.system_status_panel)
        self.logged_in_users_value = QtWidgets.QLabel("0", self.system_status_panel)
        self.not_logged_in_users_value = QtWidgets.QLabel("0", self.system_status_panel)
        status_layout.addRow("Connected users", self.connected_users_value)
        status_layout.addRow("Logged-in users", self.logged_in_users_value)
        status_layout.addRow("Not logged-in users", self.not_logged_in_users_value)
        self.system_status_panel.hide()
        content_layout.addWidget(self.system_status_panel)

        log_header_layout = QHBoxLayout()
        log_header_layout.setContentsMargins(0, 0, 0, 0)
        log_header_layout.addWidget(QtWidgets.QLabel("Application log", self.centralwidget))
        log_header_layout.addStretch()
        self.log_toggle_button = QtWidgets.QToolButton(self.centralwidget)
        self.log_toggle_button.setObjectName("log_toggle_button")
        self.log_toggle_button.setToolTip("Collapse application log")
        self.log_toggle_button.setArrowType(QtCore.Qt.DownArrow)
        self.log_toggle_button.clicked.connect(self.toggle_application_log)
        log_header_layout.addWidget(self.log_toggle_button)
        content_layout.addLayout(log_header_layout)

        self.application_log = QtWidgets.QPlainTextEdit(self.centralwidget)
        self.application_log.setObjectName("application_log")
        self.application_log.setReadOnly(True)
        self.application_log.document().setMaximumBlockCount(1000)
        self.application_log.setPlaceholderText("Application log")
        self.application_log.setMinimumWidth(360)
        content_layout.addWidget(self.application_log, 1)

        self.rocket_illustration = RocketIllustrationWidget(self.centralwidget)
        main_layout.addWidget(self.rocket_illustration)

        main_window.setCentralWidget(self.centralwidget)

        self.statusbar = QtWidgets.QStatusBar(main_window)
        self.statusbar.setObjectName("statusbar")
        self.statusbar.showMessage("Phase: not connected")
        main_window.setStatusBar(self.statusbar)

        self.connect_button.setEnabled(True)
        self.shutdown_button.setEnabled(False)
        self.client_button.setEnabled(False)
        self.admin_button.setEnabled(False)
        self.notification_button.setEnabled(False)

        self.system_status_refresh_timer = QtCore.QTimer(self)
        self.system_status_refresh_timer.setInterval(context.system_status_refresh_interval_ms)
        self.system_status_refresh_timer.timeout.connect(self.__controller.request_system_status)

        QtCore.QMetaObject.connectSlotsByName(main_window)
        self.__controller.network_status_model.network_status_model_changed.connect(self.connected_status_change)
        self.__controller.system_status_model.system_status_model_changed.connect(self.system_status_change)
        self.__session.remote_system_connection_failed.connect(self.connection_failed)

    @QtCore.pyqtSlot(str)
    def append_log_text(self, text):
        cursor = self.application_log.textCursor()
        cursor.movePosition(QtGui.QTextCursor.End)
        cursor.insertText(text)
        self.application_log.setTextCursor(cursor)
        self.application_log.ensureCursorVisible()

    @QtCore.pyqtSlot()
    def toggle_application_log(self):
        should_show = self.application_log.isHidden()
        self.application_log.setVisible(should_show)
        self.log_toggle_button.setArrowType(QtCore.Qt.DownArrow if should_show else QtCore.Qt.RightArrow)
        self.log_toggle_button.setToolTip(
            "Collapse application log" if should_show else "Expand application log")

    @QtCore.pyqtSlot()
    def system_status_change(self):
        status = self.__controller.system_status_model.contents
        self.connected_users_value.setText(str(status.get("connectedUsers", 0)))
        self.logged_in_users_value.setText(str(status.get("loggedInUsers", 0)))
        self.not_logged_in_users_value.setText(str(status.get("notLoggedInUsers", 0)))
        self.system_status_panel.show()

    def connected_status_change(self, _=None):
        # During teardown, delayed network-state signals can arrive after widgets are deleted.
        try:
            if self.__controller.network_status_model.connected:
                self.statusbar.showMessage("Phase: connected")
                self.connect_button.setEnabled(False)
                self.client_button.setEnabled(True)
                self.shutdown_button.setEnabled(True)
                self.admin_button.setEnabled(True)
                self.notification_button.setEnabled(True)
                self.__controller.request_system_status()
                self.system_status_refresh_timer.start()
            else:
                self.statusbar.showMessage("Phase: not connected")
                self.system_status_refresh_timer.stop()
                self.connect_button.setEnabled(True)
                self.client_button.setEnabled(False)
                self.shutdown_button.setEnabled(False)
                self.admin_button.setEnabled(False)
                self.notification_button.setEnabled(False)
                self.system_status_panel.hide()
        except RuntimeError:
            return

    def received_notification_event(self, payload_dict):
        if payload_dict is not None:
            notifications_container = decode_and_parse(payload_dict["data"])

            if len(notifications_container["notifications"]) == 0:
                return

            if not self.notif_window.isVisible():
                palette = QtGui.QPalette(self.notification_button.palette())
                if self.__notification_default_color is None:
                    self.__notification_default_color = palette.color(QtGui.QPalette.ButtonText)
                palette.setColor(QtGui.QPalette.ButtonText, QtGui.QColor("yellow"))
                self.notification_button.setPalette(palette)
            self.__notif_controller.receive_events(self.__session.id, payload_dict)

    def connect_on_click(self):
        try:
            self.__controller.connect_to_subspace()
        except (OSError, ValueError, TypeError, ProtocolFramingError) as error:
            self.connection_failed(str(error))

    @QtCore.pyqtSlot(str)
    def connection_failed(self, error):
        self.__session.disconnect()
        self.connected_status_change()
        message = "Connection failed: {}. Check the server and connection settings, then retry.".format(error)
        self.statusbar.showMessage(message)
        self.append_log_text(message + "\n")

    def client_on_click(self):
        if self.client_window is None:
            self.client_window = RemoteClientWindow(self.__client_controller, self.__notif_controller,
                                                    self.__access_request_controller, self.__welcome_controller,
                                                    self.__messaging_controller, self.__chat_controller,
                                                    administrator_session_id=self.__session.id)
        self.__client_controller.get_all_remote_systems()
        self.client_window.show()

    def admin_on_click(self):
        if self.admin_window is None:
            self.admin_window = UiAdminWindow(self.__context.get_controller("admin_controller"),
                                              WelcomeEditWindow(self.__session.id, self.__welcome_controller))
        self.admin_window.show()

    def notif_on_click(self):
        if self.notif_window is None:
            self.notif_window = NotificationsDash(self.__session.id, self.__notif_controller)
        if self.__notification_default_color is not None:
            palette = QtGui.QPalette(self.notification_button.palette())
            palette.setColor(QtGui.QPalette.ButtonText, self.__notification_default_color)
            self.notification_button.setPalette(palette)
        self.__notif_controller.request_notifications(self.__session.id, "8")
        self.notif_window.show()

    def messages_on_click(self):
        if self.message_viewer is None:
            self.message_viewer = NetworkMessageViewer(self.__message_container, skip_timer=self.skip_network_timer)
        self.message_viewer.show()

    def shutdown_on_click(self):
        self.__controller.shutdown()
        if self.admin_window is not None:
            self.admin_window.close()
        sleep(1)
        QtWidgets.qApp.quit()
