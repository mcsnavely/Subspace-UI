# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import logging
from logging.handlers import RotatingFileHandler
import os
import sys

from PyQt6 import QtCore, QtNetwork, QtWidgets

from server_manager import __version__, macos
from server_manager.paths import manager_home
from server_manager.settings import ManagerSettings, discover_default_targets
from server_manager.ui.controller import ServerController
from server_manager.ui.menu_bar import MenuBarItem
from server_manager.ui.window import ManagerWindow
from utils.legal_notice import log_startup_notice


logger = logging.getLogger(__name__)
SHOW_MESSAGE = b"show"


def instance_name():
    return f"subspace-server-manager-{os.getuid()}"


def configure_logging():
    home = manager_home()
    home.mkdir(parents=True, exist_ok=True, mode=0o700)
    handler = RotatingFileHandler(home / "manager.log", maxBytes=1024 * 1024, backupCount=2, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=[handler, logging.StreamHandler()])


def notify_running_instance(name):
    """Ask an already running manager to show its window; True when one answered."""
    socket = QtNetwork.QLocalSocket()
    socket.connectToServer(name)
    if not socket.waitForConnected(500):
        return False
    socket.write(SHOW_MESSAGE)
    socket.waitForBytesWritten(500)
    socket.disconnectFromServer()
    return True


class ServerManagerApplication(QtCore.QObject):
    def __init__(self, application, settings=None, controller=None, instance=None):
        super().__init__(application)
        self.application = application
        self.settings = settings or ManagerSettings()
        discover_default_targets(self.settings)
        self.controller = controller or ServerController(self.settings, parent=self)
        self.window = ManagerWindow(self.controller)
        self.menu_bar = MenuBarItem(self.controller, self.window, self.quit, self)
        self.server = QtNetwork.QLocalServer(self)
        name = instance or instance_name()
        QtNetwork.QLocalServer.removeServer(name)
        if not self.server.listen(name):
            logger.warning("Unable to listen for other manager instances: %s", self.server.errorString())
        self.server.newConnection.connect(self._instance_message)

    def _instance_message(self):
        while self.server.hasPendingConnections():
            connection = self.server.nextPendingConnection()
            connection.waitForReadyRead(500)
            if bytes(connection.readAll()) == SHOW_MESSAGE:
                self.show_window()
            connection.disconnectFromServer()

    def show_window(self, pane=None):
        macos.activate()
        self.window.present(pane)

    def start(self):
        self.menu_bar.show()
        self.controller.start_polling()
        if not self.settings.targets or not QtWidgets.QSystemTrayIcon.isSystemTrayAvailable():
            self.show_window("general")

    def quit(self):
        """Quit the menu-bar app only; running servers keep running under launchd."""
        logger.info("Quitting SubSpace Server; managed servers keep running.")
        self.controller.shutdown()
        self.menu_bar.hide()
        self.server.close()
        self.application.quit()


def main():
    configure_logging()
    log_startup_notice(logger, "SubSpace Server menu-bar app", __version__)
    application = QtWidgets.QApplication(sys.argv)
    application.setApplicationName("SubSpace Server")
    application.setApplicationDisplayName("SubSpace Server")
    application.setOrganizationDomain("mikoshi.app")
    application.setQuitOnLastWindowClosed(False)
    if notify_running_instance(instance_name()):
        logger.info("SubSpace Server is already running; showed its window.")
        return 0
    macos.set_menu_bar_only(True)
    manager = ServerManagerApplication(application)
    manager.start()
    logger.info("SubSpace Server menu-bar app started.")
    return application.exec()
