import socket

from PyQt5 import QtCore, QtWidgets

from admin_main import Ui_AdminWindow

global s


class Ui_MainWindow(object):
    admin_window = None

    def __init__(self):
        global s
        s = None

    def connect_on_click(self):
        global s
        if s is not None:
            return
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            print("Socket successfully created")
            s.connect(("127.0.0.1", 700))
            print("the socket has successfully connected to sub-space")
            self.statusbar.showMessage("Status: connected")
            self.connect_button.setEnabled(False)
            self.shutdown_button.setEnabled(True)
            self.admin_button.setEnabled(True)
        except socket.error as err:
            print("socket creation failed with error %s" % err)
            s = None
            self.statusbar.showMessage("Status: not connected")

    def admin_on_click(self):
        global s
        if s is None:
            return
        if self.admin_window is None:
            self.admin_window = Ui_AdminWindow()
            self.admin_window.set_socket(s)
        self.admin_window.show()

    def shutdown_on_click(self):
        global s
        if s is None:
            return
        shutdown_message = b'{"originalRequestId":"","requestId":"test_1","originator":"TEST","originatorType":0,' \
                           b'"targetType":0,"targetKey":"AdminComponent","targetAction":"SHUTDOWN",' \
                           b'"payLoadType":0,"payload":""}\n'

        s.sendall(shutdown_message)
        resp = s.recv(4096)
        print(resp)
        s.close()
        s = None
        self.statusbar.showMessage("Status: not connected")
        self.connect_button.setEnabled(True)
        self.admin_button.setEnabled(False)
        self.shutdown_button.setEnabled(False)
        if self.admin_window is not None:
            self.admin_window.close()

    def setupUi(self, MainWindow):
        MainWindow.setObjectName("MainWindow")
        MainWindow.setFixedSize(451, 74)
        MainWindow.setWindowOpacity(0.9)

        self.centralwidget = QtWidgets.QWidget(MainWindow)
        self.centralwidget.setObjectName("centralwidget")

        self.shutdown_button = QtWidgets.QPushButton(self.centralwidget)
        self.shutdown_button.setGeometry(QtCore.QRect(90, 10, 91, 26))
        self.shutdown_button.setObjectName("shutdown_button")
        self.shutdown_button.clicked.connect(self.shutdown_on_click)

        self.connect_button = QtWidgets.QPushButton(self.centralwidget)
        self.connect_button.setGeometry(QtCore.QRect(10, 10, 81, 26))
        self.connect_button.setObjectName("connect_button")
        self.connect_button.clicked.connect(self.connect_on_click)

        self.admin_button = QtWidgets.QPushButton(self.centralwidget)
        self.admin_button.setGeometry(QtCore.QRect(200, 10, 81, 26))
        self.admin_button.setObjectName("admin_button")
        self.admin_button.clicked.connect(self.admin_on_click)

        MainWindow.setCentralWidget(self.centralwidget)

        self.statusbar = QtWidgets.QStatusBar(MainWindow)
        self.statusbar.setObjectName("statusbar")
        self.statusbar.showMessage("Status: not connected")
        MainWindow.setStatusBar(self.statusbar)

        self.connect_button.setEnabled(True)
        self.shutdown_button.setEnabled(False)
        self.admin_button.setEnabled(False)

        self.retranslateUi(MainWindow)
        QtCore.QMetaObject.connectSlotsByName(MainWindow)

    def retranslateUi(self, MainWindow):
        _translate = QtCore.QCoreApplication.translate
        MainWindow.setWindowTitle(_translate("MainWindow", "SubSpace"))
        self.shutdown_button.setText(_translate("MainWindow", "Shutdown"))
        self.connect_button.setText(_translate("MainWindow", "Connect"))
        self.admin_button.setText(_translate("MainWindow", "Admin"))


# make this and executable stand-alone
if __name__ == "__main__":
    import sys

    app = QtWidgets.QApplication(sys.argv)
    MainWindow = QtWidgets.QMainWindow()
    ui = Ui_MainWindow()
    ui.setupUi(MainWindow)
    MainWindow.show()
    sys.exit(app.exec_())
