from time import sleep

from PyQt5 import QtCore, QtWidgets, QtGui
from PyQt5.QtWidgets import QHBoxLayout

from view.custom_ui_components.access_request.access_request_widget import AccessRequestWindow
from view.custom_ui_components.admin.admin_main_ui import UiAdminWindow
from view.custom_ui_components.network_messages.network_message_viewer import NetworkMessageViewer
from view.custom_ui_components.notifications.notification_widget import NotificationsDash
from view.custom_ui_components.remote_client.remote_client_widget import RemoteClientWindow


class UiMainWindow(object):

    def __init__(self, main_window, context, message_container):
        self.__context = context
        self.__message_container = message_container
        self.__controller = context.get_controller("main_controller")
        self.__notif_controller = self.__context.get_controller("notification_controller")
        self.__event_controller = self.__context.get_controller("event_controller")
        self.__access_request_controller = self.__context.get_controller("access_request_controller")
        self.__client_controller = self.__context.get_controller("client_controller")
        self.__event_controller.add_event_listener("NOTIFICATIONS", self.received_notification_event)

        self.skip_network_timer = False
        self.admin_window = None
        self.client_window = None
        self.access_request_form = None
        self.message_viewer = None

        main_window.setObjectName("MainWindow")
        main_window.setFixedSize(900, 74)
        main_window.setWindowOpacity(0.9)
        main_window.setWindowTitle("Sub-Space")

        self.centralwidget = QtWidgets.QWidget(main_window)
        self.centralwidget.setObjectName("centralwidget")
        main_layout = QHBoxLayout()
        self.centralwidget.setLayout(main_layout)

        self.shutdown_button = QtWidgets.QPushButton(self.centralwidget)
        main_layout.addWidget(self.shutdown_button)
        self.shutdown_button.setObjectName("shutdown_button")
        self.shutdown_button.clicked.connect(self.shutdown_on_click)
        self.shutdown_button.setText("Shutdown")

        self.connect_button = QtWidgets.QPushButton(self.centralwidget)
        main_layout.addWidget(self.connect_button)
        self.connect_button.setObjectName("connect_button")
        self.connect_button.clicked.connect(self.connect_on_click)
        self.connect_button.setText("Connect")

        self.client_button = QtWidgets.QPushButton(self.centralwidget)
        main_layout.addWidget(self.client_button)
        self.client_button.setObjectName("client_button")
        self.client_button.clicked.connect(self.client_on_click)
        self.client_button.setText("Client")

        self.admin_button = QtWidgets.QPushButton(self.centralwidget)
        main_layout.addWidget(self.admin_button)
        self.admin_button.setObjectName("admin_button")
        self.admin_button.clicked.connect(self.admin_on_click)
        self.admin_button.setText("Admin")

        self.notification_button = QtWidgets.QPushButton(self.centralwidget)
        main_layout.addWidget(self.notification_button)
        self.notification_button.setObjectName("notification_button")
        self.notification_button.clicked.connect(self.notif_on_click)
        self.notification_button.setText("Notifications")
        self.__notification_default_color = None

        self.notif_window = NotificationsDash(self.__notif_controller)

        self.request_access_button = QtWidgets.QPushButton(self.centralwidget)
        main_layout.addWidget(self.request_access_button)
        self.request_access_button.setText("Request Access")
        self.request_access_button.clicked.connect(self.request_access_on_click)

        self.messages_button = QtWidgets.QPushButton(self.centralwidget)
        main_layout.addWidget(self.messages_button)
        self.messages_button.setText("Network Messages")
        self.messages_button.clicked.connect(self.messages_on_click)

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
        self.request_access_button.setEnabled(False)

        QtCore.QMetaObject.connectSlotsByName(main_window)
        self.__controller.network_status_model.network_status_model_changed.connect(self.connected_status_change)
        self.__access_request_controller.registration_form_model.registration_form_received.connect(
            self.registration_form_received)

    def connected_status_change(self):
        if self.__controller.network_status_model.connected:
            self.statusbar.showMessage("Phase: connected")
            self.connect_button.setEnabled(False)
            self.client_button.setEnabled(True)
            self.shutdown_button.setEnabled(True)
            self.admin_button.setEnabled(True)
            self.notification_button.setEnabled(True)
            self.request_access_button.setEnabled(True)
        else:
            self.statusbar.showMessage("Phase: not connected")
            self.connect_button.setEnabled(True)
            self.client_button.setEnabled(False)
            self.shutdown_button.setEnabled(False)
            self.admin_button.setEnabled(False)
            self.notification_button.setEnabled(False)
            self.request_access_button.setEnabled(False)

    def received_notification_event(self, payload_dict):
        if payload_dict is not None:
            print("NOTIFICATION EVENT PROCESSED!  ", payload_dict)
            if not self.notif_window.isVisible():
                palette = QtGui.QPalette(self.notification_button.palette())
                if self.__notification_default_color is None:
                    self.__notification_default_color = palette.color(QtGui.QPalette.ButtonText)
                palette.setColor(QtGui.QPalette.ButtonText, QtGui.QColor("yellow"))
                self.notification_button.setPalette(palette)
            self.__notif_controller.receive_events(payload_dict)

    def connect_on_click(self):
        self.__controller.connect_to_subspace()

    def client_on_click(self):
        if self.client_window is None:
            self.client_window = RemoteClientWindow(self.__client_controller, self.__notif_controller,
                                                    self.__access_request_controller)
        self.__client_controller.get_all_remote_systems()
        self.client_window.show()

    def admin_on_click(self):
        if self.admin_window is None:
            self.admin_window = UiAdminWindow(self.__context.get_controller("admin_controller"))
        self.admin_window.show()

    def notif_on_click(self):
        if self.notif_window is None:
            self.notif_window = NotificationsDash(self.__notif_controller)
        if self.__notification_default_color is not None:
            palette = QtGui.QPalette(self.notification_button.palette())
            palette.setColor(QtGui.QPalette.ButtonText, self.__notification_default_color)
            self.notification_button.setPalette(palette)
        self.__notif_controller.request_notifications("8")
        self.notif_window.show()

    def request_access_on_click(self):
        self.__access_request_controller.request_access()

    def registration_form_received(self):
        form_dict = self.__access_request_controller.registration_form_model.contents
        self.access_request_form = AccessRequestWindow(self.__access_request_controller, form_dict)
        self.access_request_form.show()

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
