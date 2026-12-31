# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtCore, QtWidgets

from controller.services.messaging.Protocol import ProtocolFramingError


class ConnectionWorker(QtCore.QThread):
    failed = QtCore.pyqtSignal(str)

    def __init__(self, connect, parent):
        super().__init__(parent)
        self.__connect = connect

    def run(self):
        try:
            self.__connect()
        except (OSError, ValueError, TypeError, ProtocolFramingError) as error:
            self.failed.emit(str(error))


class StartupProgress(QtWidgets.QWidget):
    def __init__(self, dashboard, ui, context):
        super().__init__(None, QtCore.Qt.WindowType.SplashScreen | QtCore.Qt.WindowType.FramelessWindowHint)
        self.setObjectName("startupProgress")
        self.setWindowTitle("Connecting to Sub-Space")
        self.setFixedSize(320, 44)
        self.__dashboard = dashboard
        self.__ui = ui
        self.__finished = False
        self.progress_bar = QtWidgets.QProgressBar(self)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setAccessibleName("Server connection progress")
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.addWidget(self.progress_bar)
        self.move(QtWidgets.QApplication.primaryScreen().availableGeometry().center() - self.rect().center())

        session = context.get_local_session()
        session.network.connection_progress.connect(self.set_progress)
        session.remote_system_connected.connect(self.connected)
        session.remote_system_connection_failed.connect(self.show_dashboard)
        self.__login_timeout = QtCore.QTimer(self)
        self.__login_timeout.setSingleShot(True)
        self.__login_timeout.setInterval(15000)
        self.__login_timeout.timeout.connect(self.login_timed_out)
        self.worker = ConnectionWorker(
            context.get_controller("main_controller").connect_to_subspace,
            QtWidgets.QApplication.instance())
        self.worker.failed.connect(self.connection_failed)
        self.worker.finished.connect(self.wait_for_login)
        QtCore.QTimer.singleShot(0, self.worker.start)

    @QtCore.pyqtSlot(int)
    def set_progress(self, value):
        if not self.__finished:
            self.progress_bar.setValue(max(self.progress_bar.value(), value))

    @QtCore.pyqtSlot()
    def wait_for_login(self):
        if not self.__finished:
            self.set_progress(85)
            self.__login_timeout.start()

    @QtCore.pyqtSlot()
    def connected(self):
        if not self.__finished:
            self.set_progress(100)
            self.progress_bar.repaint()
            self.show_dashboard()

    @QtCore.pyqtSlot(str)
    def connection_failed(self, error):
        if not self.__finished:
            self.__ui.connection_failed(error)
            self.show_dashboard()

    @QtCore.pyqtSlot()
    def login_timed_out(self):
        self.connection_failed("Timed out waiting for the server login response")

    def show_dashboard(self, _error=None):
        if self.__finished:
            return
        self.__finished = True
        self.__login_timeout.stop()
        self.__dashboard.show()
        self.close()
