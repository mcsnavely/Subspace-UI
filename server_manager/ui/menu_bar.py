# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import logging

from PyQt6 import QtGui, QtWidgets

from server_manager.runtime import INSTALLED
from server_manager.service import ServerState
from server_manager.ui.icons import status_dot, status_icon


logger = logging.getLogger(__name__)


class MenuBarItem(QtWidgets.QSystemTrayIcon):
    """The status item: a template icon whose native menu mirrors the window's actions."""

    def __init__(self, controller, window, quit_application, parent=None):
        super().__init__(status_icon(ServerState.STOPPED), parent)
        self.controller = controller
        self.window = window
        self.quit_application = quit_application
        self.menu = QtWidgets.QMenu()
        self.menu.aboutToShow.connect(self.update_menu)
        self.status_action = self.menu.addAction("SubSpace Server")
        self.status_action.setEnabled(False)
        self.detail_action = self.menu.addAction("")
        self.detail_action.setEnabled(False)
        self.menu.addSeparator()
        self.start_action = self.menu.addAction("Start Server", controller.start)
        self.stop_action = self.menu.addAction("Stop Server", controller.stop)
        self.restart_action = self.menu.addAction("Restart Server", controller.restart)
        self.client_action = self.menu.addAction("Open SubSpace Client", controller.open_client)
        self.menu.addSeparator()
        self.servers_menu = self.menu.addMenu("Server")
        self.database_menu = self.menu.addMenu("Database")
        self.create_database_action = self.database_menu.addAction(
            "Create Database…", lambda: self._present_then(lambda: window.database_command("--create-db")))
        self.load_database_action = self.database_menu.addAction(
            "Load Seed Data…", lambda: self._present_then(lambda: window.database_command("--load-db")))
        self.pane_actions = {
            "general": self.menu.addAction("Overview…", lambda: window.present("general")),
            "settings": self.menu.addAction("Server Settings…", lambda: window.present("settings")),
            "users": self.menu.addAction("Users…", lambda: window.present("users")),
            "roles": self.menu.addAction("Roles…", lambda: window.present("roles")),
            "logs": self.menu.addAction("View Logs…", lambda: window.present("logs")),
        }
        self.pane_actions["settings"].setShortcut(QtGui.QKeySequence.StandardKey.Preferences)
        self.menu.addSeparator()
        self.keep_awake_action = self._toggle("Keep Mac Awake While Running", controller.set_keep_awake)
        self.start_at_login_action = self._toggle("Start Server at Login", controller.set_server_starts_at_login)
        self.open_at_login_action = self._toggle("Open at Login", controller.set_opens_at_login)
        if not controller.is_macos:
            for action in (self.keep_awake_action, self.start_at_login_action, self.open_at_login_action):
                action.setVisible(False)
        self.menu.addSeparator()
        self.about_action = self.menu.addAction("About SubSpace Server", self.about)
        self.quit_action = self.menu.addAction("Quit SubSpace Server", quit_application)
        self.quit_action.setShortcut(QtGui.QKeySequence.StandardKey.Quit)
        self.setContextMenu(self.menu)
        self.activated.connect(self._activated)
        controller.status_changed.connect(self.update_status)
        controller.busy_changed.connect(lambda _busy: self.update_menu())
        controller.targets_changed.connect(self.update_menu)
        controller.notification.connect(self.notify)
        self.update_status(controller.status)

    def _toggle(self, title, handler):
        action = self.menu.addAction(title)
        action.setCheckable(True)
        action.toggled.connect(handler)
        return action

    def _present_then(self, action):
        self.window.present("general")
        action()

    def _activated(self, reason):
        if reason == QtWidgets.QSystemTrayIcon.ActivationReason.DoubleClick:
            self.window.present("general")

    def update_status(self, status):
        state = status.state if status else ServerState.STOPPED
        self.setIcon(status_icon(state))
        target = self.controller.target
        self.setToolTip(f"SubSpace Server — {state.value}" if target else "SubSpace Server")
        self.update_menu()

    def update_menu(self):
        status = self.controller.status
        target = self.controller.target
        busy = self.controller.busy
        state = status.state if status else ServerState.STOPPED
        running = status is not None and status.active
        self.status_action.setText(f"{target.name}: {state.value}" if target else "No Server Configured")
        self.status_action.setIcon(status_dot(state))
        detail = status.detail if status and status.detail else ""
        if status and status.pid:
            detail = f"{detail} · PID {status.pid}" if detail else f"PID {status.pid}"
        self.detail_action.setText(detail)
        self.detail_action.setVisible(bool(detail))
        self.start_action.setEnabled(target is not None and not busy and not running
                                     and state != ServerState.EXTERNAL)
        self.stop_action.setEnabled(target is not None and not busy and running)
        self.restart_action.setEnabled(target is not None and not busy and running)
        self.client_action.setVisible(target is not None and target.kind == INSTALLED)
        self.client_action.setEnabled(state == ServerState.RUNNING)
        self.database_menu.setEnabled(target is not None and not busy)
        for key, action in self.pane_actions.items():
            action.setEnabled(key == "general" or target is not None)
        for action, value in ((self.keep_awake_action, self.controller.keep_awake),
                              (self.start_at_login_action, self.controller.server_starts_at_login),
                              (self.open_at_login_action, self.controller.opens_at_login)):
            action.blockSignals(True)
            action.setChecked(value)
            action.blockSignals(False)
        self.keep_awake_action.setEnabled(target is not None)
        self.start_at_login_action.setEnabled(target is not None and not busy)
        self._rebuild_servers_menu(busy)

    def _rebuild_servers_menu(self, busy):
        self.servers_menu.clear()
        group = QtGui.QActionGroup(self.servers_menu)
        group.setExclusive(True)
        for target in self.controller.settings.targets:
            action = self.servers_menu.addAction(target.name)
            action.setToolTip(str(target.path))
            action.setCheckable(True)
            action.setChecked(target == self.controller.target)
            action.setEnabled(not busy)
            action.triggered.connect(lambda _checked=False, chosen=target: self.controller.select_target(chosen))
            group.addAction(action)
        if self.controller.settings.targets:
            self.servers_menu.addSeparator()
        self.servers_menu.addAction("Add Installed Server…",
                                    lambda: self._present_then(self.window.add_installed_server))
        self.servers_menu.addAction("Add Development Build…",
                                    lambda: self._present_then(self.window.add_development_build))
        remove = self.servers_menu.addAction("Remove from List…",
                                             lambda: self._present_then(self.window.remove_server))
        remove.setEnabled(self.controller.target is not None and not busy)

    def notify(self, title, message, error):
        icon = (QtWidgets.QSystemTrayIcon.MessageIcon.Warning if error
                else QtWidgets.QSystemTrayIcon.MessageIcon.Information)
        self.showMessage(title, message, icon, 8000)

    def about(self):
        self.window.present()
        return self.window.show_about()
