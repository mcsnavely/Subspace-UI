import socket

from PyQt5 import QtCore, QtWidgets

from admin_main_ui import UiAdminWindow
from messaging.Protocol import Protocol


class UiMainWindow(object):

    def __init__(self, MainWindow):
        self.s = None
        self.protocol = Protocol(use_encryption=True)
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

    def connect_on_click(self):
        if self.s is not None:
            return
        try:
            self.s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            print("Socket successfully created")
            self.s.connect(("127.0.0.1", 700))
            print("the __socket has successfully connected to sub-space")

            done = False
            while not done:
                done = self.protocol.connect_as_client(self.s)
            self.protocol.login_to_subspace(self.s)

            self.statusbar.showMessage("Phase: connected")
            self.connect_button.setEnabled(False)
            self.shutdown_button.setEnabled(True)
            self.admin_button.setEnabled(True)
        except socket.error as err:
            print("__socket creation failed with error %s" % err)
            self.s.close()
            self.s = None
            self.statusbar.showMessage("Phase: not connected")

    def admin_on_click(self):
        if self.s is None:
            return
        if self.admin_window is None:
            self.admin_window = UiAdminWindow(self.s, self.protocol)
        self.admin_window.show()

    def shutdown_on_click(self):
        if self.s is None:
            return
        shutdown_message = b'{"originalRequestId":"","requestId":"test_1","originator":"TEST","originatorType":0,' \
                           b'"targetType":0,"targetKey":"AdminComponent","targetAction":"SHUTDOWN",' \
                           b'"payLoadType":0,"payload":""}'

        self.protocol.send_all(self.s, shutdown_message)
        self.s.close()
        self.s = None
        self.statusbar.showMessage("Phase: not connected")
        self.connect_button.setEnabled(True)
        self.admin_button.setEnabled(False)
        self.shutdown_button.setEnabled(False)
        if self.admin_window is not None:
            self.admin_window.close()


# make this an executable stand-alone
if __name__ == "__main__":
    import sys

    app = QtWidgets.QApplication(sys.argv)
    MainWindow = QtWidgets.QMainWindow()
    ui = UiMainWindow(MainWindow)
    MainWindow.show()
    sys.exit(app.exec_())
