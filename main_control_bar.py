from PyQt5 import QtCore, QtWidgets

from ApplicationRegistry import ApplicationRegistry
from admin_main_ui import UiAdminWindow


class UiMainWindow(object):

    def __init__(self, MainWindow):
        self.app_reg = ApplicationRegistry.get_instance()

        self.admin_window = None

        MainWindow.setObjectName("MainWindow")
        MainWindow.setFixedSize(451, 74)
        MainWindow.setWindowOpacity(0.9)
        MainWindow.setWindowTitle("Sub-Space")

        self.centralwidget = QtWidgets.QWidget(MainWindow)
        self.centralwidget.setObjectName("centralwidget")

        self.shutdown_button = QtWidgets.QPushButton(self.centralwidget)
        self.shutdown_button.setGeometry(QtCore.QRect(90, 10, 91, 26))
        self.shutdown_button.setObjectName("shutdown_button")
        self.shutdown_button.clicked.connect(self.shutdown_on_click)
        self.shutdown_button.setText("Shutdown")

        self.connect_button = QtWidgets.QPushButton(self.centralwidget)
        self.connect_button.setGeometry(QtCore.QRect(10, 10, 81, 26))
        self.connect_button.setObjectName("connect_button")
        self.connect_button.clicked.connect(self.connect_on_click)
        self.connect_button.setText("Connect")

        self.admin_button = QtWidgets.QPushButton(self.centralwidget)
        self.admin_button.setGeometry(QtCore.QRect(200, 10, 81, 26))
        self.admin_button.setObjectName("admin_button")
        self.admin_button.clicked.connect(self.admin_on_click)
        self.admin_button.setText("Admin")

        MainWindow.setCentralWidget(self.centralwidget)

        self.statusbar = QtWidgets.QStatusBar(MainWindow)
        self.statusbar.setObjectName("statusbar")
        self.statusbar.showMessage("Phase: not connected")
        MainWindow.setStatusBar(self.statusbar)

        self.connect_button.setEnabled(True)
        self.shutdown_button.setEnabled(False)
        self.admin_button.setEnabled(False)

        QtCore.QMetaObject.connectSlotsByName(MainWindow)

        self.app_reg.get_service("network_service").ready_status_changed.connect(self.connected_status_change)

    def connected_status_change(self):
        if self.app_reg.get_service("network_service").is_ready():
            self.statusbar.showMessage("Phase: connected")
            self.connect_button.setEnabled(False)
            self.shutdown_button.setEnabled(True)
            self.admin_button.setEnabled(True)
        else:
            self.statusbar.showMessage("Phase: not connected")
            self.connect_button.setEnabled(True)
            self.shutdown_button.setEnabled(False)
            self.admin_button.setEnabled(False)

    def connect_on_click(self):
        self.app_reg.get_service("network_service").connect_to_subspace("127.0.0.1", 700)

    def admin_on_click(self):
        if self.admin_window is None:
            self.admin_window = UiAdminWindow(self.s, self.protocol)
        self.admin_window.show()

    def shutdown_on_click(self):
        self.app_reg.get_service("network_service").shutdown()
        self.statusbar.showMessage("Phase: not connected")
        self.connect_button.setEnabled(True)
        self.admin_button.setEnabled(False)
        self.shutdown_button.setEnabled(False)
        if self.admin_window is not None:
            self.admin_window.close()
        QtWidgets.qApp.quit()


