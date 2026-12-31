# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import logging
import subprocess
import sys

from PyQt6 import QtCore, QtGui, QtWidgets

from installer.server_properties import PROPERTY_DEFAULTS, PROPERTY_LABELS
from installer.server_property_widgets import (
    create_property_editor,
    property_editor_value,
    set_property_editor_value,
)
from server_manager.runtime import DEVELOPMENT, INSTALLED, default_role
from server_manager.service import ServerState
from server_manager import __version__
from server_manager.ui import prompts
from utils.about_dialog import add_about_menu, show_about
from server_manager.ui.dialogs import RoleEditorDialog, UserEditorDialog
from server_manager.ui.icons import status_dot


logger = logging.getLogger(__name__)
ThemeIcon = QtGui.QIcon.ThemeIcon
PANES = (
    ("general", "General", ThemeIcon.Computer),
    ("settings", "Settings", ThemeIcon.DocumentProperties),
    ("users", "Users", ThemeIcon.UserAvailable),
    ("roles", "Roles", ThemeIcon.SystemLockScreen),
    ("logs", "Logs", ThemeIcon.FormatJustifyLeft),
)


def _secondary(text=""):
    label = QtWidgets.QLabel(text)
    label.setWordWrap(True)
    label.setTextFormat(QtCore.Qt.TextFormat.PlainText)
    label.setForegroundRole(QtGui.QPalette.ColorRole.PlaceholderText)
    label.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
    return label


def _group(title):
    """A rounded inset group like the sections of a macOS settings pane."""
    box = QtWidgets.QGroupBox(title)
    box.setFlat(False)
    return box


def _small_button(icon, tooltip, parent):
    button = QtWidgets.QToolButton(parent)
    button.setIcon(QtGui.QIcon.fromTheme(icon))
    button.setToolTip(tooltip)
    button.setAutoRaise(False)
    return button


class GeneralPane(QtWidgets.QWidget):
    def __init__(self, controller, window):
        super().__init__(window)
        self.controller = controller
        self.window_ = window
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(14)

        header = QtWidgets.QHBoxLayout()
        self.dot = QtWidgets.QLabel()
        self.state_label = QtWidgets.QLabel("No server")
        font = self.state_label.font()
        font.setPointSizeF(font.pointSizeF() * 1.45)
        font.setBold(True)
        self.state_label.setFont(font)
        header.addWidget(self.dot)
        header.addWidget(self.state_label)
        header.addStretch()
        self.start_button = QtWidgets.QPushButton("Start")
        self.stop_button = QtWidgets.QPushButton("Stop")
        self.restart_button = QtWidgets.QPushButton("Restart")
        self.client_button = QtWidgets.QPushButton("Open Client")
        self.start_button.setDefault(True)
        for button, action in ((self.start_button, controller.start), (self.stop_button, controller.stop),
                               (self.restart_button, controller.restart),
                               (self.client_button, controller.open_client)):
            button.clicked.connect(action)
            header.addWidget(button)
        layout.addLayout(header)
        self.detail_label = _secondary()
        layout.addWidget(self.detail_label)

        server_group = _group("Server")
        server_form = QtWidgets.QFormLayout(server_group)
        server_form.setLabelAlignment(QtCore.Qt.AlignmentFlag.AlignRight)
        chooser = QtWidgets.QHBoxLayout()
        self.target_combo = QtWidgets.QComboBox()
        self.target_combo.setSizeAdjustPolicy(QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.target_combo.activated.connect(self._target_chosen)
        self.add_button = _small_button(ThemeIcon.ListAdd, "Add a server", self)
        add_menu = QtWidgets.QMenu(self.add_button)
        add_menu.addAction("Add Installed Server…", window.add_installed_server)
        add_menu.addAction("Add Development Build…", window.add_development_build)
        self.add_button.setMenu(add_menu)
        self.add_button.setPopupMode(QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup)
        self.remove_button = _small_button(ThemeIcon.ListRemove, "Remove this server from the list", self)
        self.remove_button.clicked.connect(window.remove_server)
        chooser.addWidget(self.target_combo, 1)
        chooser.addWidget(self.add_button)
        chooser.addWidget(self.remove_button)
        server_form.addRow("Server:", chooser)
        self.info = {}
        for key, label in (("kind", "Type:"), ("location", "Location:"), ("jar", "Server JAR:"),
                           ("database", "Database:"), ("log", "Log:"), ("port", "Port:"), ("pid", "Process:")):
            self.info[key] = _secondary()
            server_form.addRow(label, self.info[key])
        layout.addWidget(server_group)

        options_group = _group("Options")
        options = QtWidgets.QVBoxLayout(options_group)
        self.keep_awake = QtWidgets.QCheckBox("Keep Mac awake while the server is running")
        self.keep_awake.toggled.connect(controller.set_keep_awake)
        self.start_at_login = QtWidgets.QCheckBox("Start the server when I log in")
        self.start_at_login.toggled.connect(controller.set_server_starts_at_login)
        self.open_at_login = QtWidgets.QCheckBox("Show SubSpace Server in the menu bar when I log in")
        self.open_at_login.toggled.connect(controller.set_opens_at_login)
        for check in (self.keep_awake, self.start_at_login, self.open_at_login):
            options.addWidget(check)
        sleep_note = _secondary("Idle sleep is prevented only while the server runs. Closing a laptop lid "
                                "still puts the Mac to sleep. Logging out stops the server.")
        options.addWidget(sleep_note)
        if not controller.is_macos:
            for widget in (self.keep_awake, self.start_at_login, self.open_at_login, sleep_note):
                widget.hide()
        layout.addWidget(options_group)

        database_group = _group("Database")
        database = QtWidgets.QHBoxLayout(database_group)
        self.create_database_button = QtWidgets.QPushButton("Create Database…")
        self.load_database_button = QtWidgets.QPushButton("Load Seed Data…")
        self.create_database_button.clicked.connect(lambda: window.database_command("--create-db"))
        self.load_database_button.clicked.connect(lambda: window.database_command("--load-db"))
        database.addWidget(self.create_database_button)
        database.addWidget(self.load_database_button)
        database.addStretch()
        layout.addWidget(database_group)
        layout.addStretch()

    def _target_chosen(self, index):
        target = self.target_combo.itemData(index)
        if target is not None and target != self.controller.target:
            self.controller.select_target(target)

    def reload_targets(self):
        self.target_combo.blockSignals(True)
        self.target_combo.clear()
        for target in self.controller.settings.targets:
            self.target_combo.addItem(target.name, target)
            self.target_combo.setItemData(self.target_combo.count() - 1, str(target.path),
                                          QtCore.Qt.ItemDataRole.ToolTipRole)
            if target == self.controller.target:
                self.target_combo.setCurrentIndex(self.target_combo.count() - 1)
        self.target_combo.blockSignals(False)
        self.reload_info()

    def reload_info(self):
        target = self.controller.target
        for label in self.info.values():
            label.setText("—")
        for check, value in ((self.keep_awake, self.controller.keep_awake),
                             (self.start_at_login, self.controller.server_starts_at_login),
                             (self.open_at_login, self.controller.opens_at_login)):
            check.blockSignals(True)
            check.setChecked(value)
            check.blockSignals(False)
        if target is None:
            return
        self.info["kind"].setText("Installed server" if target.kind == INSTALLED else "Development build")
        self.info["location"].setText(str(target.path))
        try:
            runtime = self.controller.runtime()
            self.info["database"].setText(str(runtime.database_path))
            self.info["log"].setText(str(runtime.log_path))
            self.info["port"].setText(str(runtime.port()))
            self.info["jar"].setText(str(runtime.server_jar))
        except (OSError, ValueError) as error:
            self.info["jar"].setText(str(error))

    def update_status(self, status, busy):
        state = status.state if status else ServerState.STOPPED
        has_target = self.controller.target is not None
        self.dot.setPixmap(status_dot(state, 12).pixmap(12, 12))
        self.state_label.setText(state.value if has_target else "No server")
        self.detail_label.setText(status.detail if status else
                                  ("" if has_target else "Add an installed server or a development build."))
        self.info["pid"].setText(str(status.pid) if status and status.pid else "—")
        running = status is not None and status.active
        self.start_button.setEnabled(has_target and not busy and not running and state != ServerState.EXTERNAL)
        self.stop_button.setEnabled(has_target and not busy and running)
        self.restart_button.setEnabled(has_target and not busy and running)
        self.client_button.setVisible(has_target and self.controller.target.kind == INSTALLED)
        self.client_button.setEnabled(state == ServerState.RUNNING)
        for widget in (self.create_database_button, self.load_database_button, self.remove_button,
                       self.target_combo, self.add_button):
            widget.setEnabled(not busy and (has_target or widget in (self.target_combo, self.add_button)))
        for check in (self.keep_awake, self.start_at_login):
            check.setEnabled(has_target and not busy)


class SettingsPane(QtWidgets.QWidget):
    def __init__(self, controller, window):
        super().__init__(window)
        self.controller = controller
        self.window_ = window
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        body = QtWidgets.QWidget()
        form = QtWidgets.QFormLayout(body)
        form.setLabelAlignment(QtCore.Qt.AlignmentFlag.AlignRight)
        form.setFieldGrowthPolicy(QtWidgets.QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self.editors = {}
        for key in PROPERTY_DEFAULTS:
            editor = create_property_editor(key, body)
            editor.setToolTip(key)
            form.addRow(PROPERTY_LABELS.get(key, key) + ":", editor)
            self.editors[key] = editor
        scroll.setWidget(body)
        layout.addWidget(scroll, 1)
        self.message = _secondary("Changes take effect the next time the server starts.")
        layout.addWidget(self.message)
        buttons = QtWidgets.QHBoxLayout()
        buttons.addStretch()
        self.revert_button = QtWidgets.QPushButton("Revert")
        self.save_button = QtWidgets.QPushButton("Save")
        self.save_button.setDefault(True)
        self.revert_button.clicked.connect(self.reload)
        self.save_button.clicked.connect(self.save)
        buttons.addWidget(self.revert_button)
        buttons.addWidget(self.save_button)
        layout.addLayout(buttons)

    def reload(self):
        try:
            values = self.controller.runtime().read_properties()
            for key, editor in self.editors.items():
                set_property_editor_value(key, editor, values[key])
        except (OSError, RuntimeError, ValueError) as error:
            logger.error("Unable to load server settings: %s", error)
            self.message.setText(f"Unable to load server settings: {error}")
            self.save_button.setEnabled(False)
            return
        self.save_button.setEnabled(True)
        self.message.setText("Changes take effect the next time the server starts.")

    def save(self):
        values = {key: property_editor_value(key, editor) for key, editor in self.editors.items()}
        try:
            self.controller.runtime().save_properties(values)
        except (OSError, RuntimeError, ValueError) as error:
            logger.error("Unable to save server settings: %s", error)
            prompts.show_error(self.window_, "Unable to Save Settings", str(error))
            return
        self.message.setText("Settings saved.")
        if self.controller.server_running and prompts.confirm(
                self.window_, "Restart the Server?", "Settings were saved.",
                "Restart the server now to apply them?", "Restart"):
            self.controller.restart()


class RecordsPane(QtWidgets.QWidget):
    """A table of users or roles with the +/− and edit controls used by macOS list editors."""

    def __init__(self, controller, window, columns, noun):
        super().__init__(window)
        self.controller = controller
        self.window_ = window
        self.noun = noun
        self.records = []
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        self.table = QtWidgets.QTableWidget(0, len(columns))
        self.table.setHorizontalHeaderLabels(columns)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.doubleClicked.connect(self.edit_selected)
        self.table.itemSelectionChanged.connect(self._selection_changed)
        layout.addWidget(self.table, 1)
        controls = QtWidgets.QHBoxLayout()
        controls.setSpacing(0)
        self.add_button = _small_button(ThemeIcon.ListAdd, f"Add {noun}", self)
        self.remove_button = _small_button(ThemeIcon.ListRemove, f"Delete {noun}", self)
        self.edit_button = QtWidgets.QPushButton("Edit…")
        self.add_button.clicked.connect(self.add)
        self.remove_button.clicked.connect(self.delete_selected)
        self.edit_button.clicked.connect(self.edit_selected)
        controls.addWidget(self.add_button)
        controls.addWidget(self.remove_button)
        controls.addStretch()
        controls.addWidget(self.edit_button)
        layout.addLayout(controls)
        self.message = _secondary()
        layout.addWidget(self.message)
        self._selection_changed()

    def selected_record(self):
        rows = self.table.selectionModel().selectedRows()
        return self.records[rows[0].row()] if rows else None

    def _selection_changed(self):
        selected = self.selected_record() is not None
        self.remove_button.setEnabled(selected)
        self.edit_button.setEnabled(selected)

    def reload(self):
        try:
            self.records = self.load()
        except (OSError, RuntimeError, ValueError) as error:
            logger.error("Unable to load %ss: %s", self.noun, error)
            self.records = []
            self.message.setText(str(error))
        else:
            self.message.setText("" if self.records else f"No {self.noun}s yet. Click + to add one.")
        self.table.setRowCount(len(self.records))
        for row, record in enumerate(self.records):
            for column, value in enumerate(self.row_values(record)):
                self.table.setItem(row, column, QtWidgets.QTableWidgetItem(value))
        self.table.resizeColumnsToContents()
        self._selection_changed()

    def _save(self, action):
        try:
            action()
        except (OSError, RuntimeError, ValueError) as error:
            logger.error("Unable to save %s: %s", self.noun, error)
            prompts.show_error(self.window_, f"Unable to Save {self.noun.title()}", str(error))
        self.reload()

    def delete_selected(self):
        record = self.selected_record()
        if record is None:
            return
        if prompts.confirm(self.window_, f"Delete {self.noun} “{self.display_name(record)}”?",
                           "This can’t be undone.", action="Delete", destructive=True):
            self._save(lambda: self.delete(record["id"]))


class UsersPane(RecordsPane):
    def __init__(self, controller, window):
        super().__init__(controller, window, ["Name", "Roles", "Status"], "user")
        self.role_names = {}

    def load(self):
        runtime = self.controller.runtime()
        roles = runtime.roles()
        self.role_names = {str(role["id"]): str(role["role"].get("name") or role["property_name"]) for role in roles}
        self.roles = roles
        return runtime.users()

    @staticmethod
    def display_name(record):
        user = record["user"]
        return f"{user.get('firstName', '')} {user.get('lastName', '')}".strip()

    def row_values(self, record):
        user = record["user"]
        roles = ", ".join(self.role_names.get(str(role), str(role)) for role in user.get("assignedRoleIds", []))
        status = "Banned" if user.get("banned") else "Blacklisted" if user.get("blackListed") else "Active"
        return [self.display_name(record), roles, status]

    def _edit(self, record):
        dialog = UserEditorDialog(self.roles, record["user"] if record else None, self.window_)
        dialog.setWindowModality(QtCore.Qt.WindowModality.WindowModal)
        if prompts.edit(dialog):
            self._save(lambda: self.controller.runtime().save_user(record["id"] if record else None, dialog.user))

    def add(self):
        self._edit(None)

    def edit_selected(self):
        record = self.selected_record()
        if record is not None:
            self._edit(record)

    def delete(self, property_id):
        self.controller.runtime().delete_user(property_id)


class RolesPane(RecordsPane):
    def __init__(self, controller, window):
        super().__init__(controller, window, ["Name", "Enabled", "Super Admin"], "role")

    def load(self):
        return self.controller.runtime().roles()

    @staticmethod
    def display_name(record):
        return str(record["role"].get("name") or record["property_name"])

    def row_values(self, record):
        role = record["role"]
        return [self.display_name(record), "Yes" if role.get("enabled") else "No",
                "Yes" if role.get("superAdmin") else "No"]

    def _edit(self, record):
        dialog = RoleEditorDialog(record["role"] if record else default_role(), self.window_)
        if record is None:
            dialog.setWindowTitle("Add role")
        dialog.setWindowModality(QtCore.Qt.WindowModality.WindowModal)
        if prompts.edit(dialog):
            self._save(lambda: self.controller.runtime().save_role(record["id"] if record else None, dialog.role))

    def add(self):
        self._edit(None)

    def edit_selected(self):
        record = self.selected_record()
        if record is not None:
            self._edit(record)

    def delete(self, property_id):
        self.controller.runtime().delete_role(property_id)


class LogsPane(QtWidgets.QWidget):
    def __init__(self, controller, window):
        super().__init__(window)
        self.controller = controller
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        controls = QtWidgets.QHBoxLayout()
        self.mode = QtWidgets.QComboBox()
        self.mode.addItem("Latest 500 Lines", False)
        self.mode.addItem("Entire Log", True)
        self.mode.currentIndexChanged.connect(self.reload)
        self.refresh_button = QtWidgets.QPushButton("Refresh")
        self.refresh_button.setIcon(QtGui.QIcon.fromTheme(ThemeIcon.ViewRefresh))
        self.refresh_button.clicked.connect(self.reload)
        self.reveal_button = QtWidgets.QPushButton("Show in Finder" if sys.platform == "darwin" else "Open Folder")
        self.reveal_button.clicked.connect(self.reveal)
        controls.addWidget(self.mode)
        controls.addStretch()
        controls.addWidget(self.refresh_button)
        controls.addWidget(self.reveal_button)
        layout.addLayout(controls)
        self.text = QtWidgets.QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setLineWrapMode(QtWidgets.QPlainTextEdit.LineWrapMode.NoWrap)
        self.text.setFont(QtGui.QFontDatabase.systemFont(QtGui.QFontDatabase.SystemFont.FixedFont))
        layout.addWidget(self.text, 1)

    def reload(self):
        try:
            content = self.controller.runtime().logs(full=self.mode.currentData())
        except (OSError, RuntimeError, ValueError) as error:
            content = str(error)
        self.text.setPlainText(content)
        self.text.moveCursor(QtGui.QTextCursor.MoveOperation.End)

    def reveal(self):
        try:
            log = self.controller.runtime().log_path
        except (OSError, RuntimeError, ValueError) as error:
            prompts.show_error(self.window(), "Unable to Show the Log", str(error))
            return
        command = ["open", "-R", str(log)] if sys.platform == "darwin" else ["xdg-open", str(log.parent)]
        logger.info("Revealing %s.", log)
        try:
            subprocess.Popen(command)
        except OSError as error:
            prompts.show_error(self.window(), "Unable to Show the Log", str(error))


ABOUT_DESCRIPTION = ("Runs your SubSpace server in the background, starts it when you log in and keeps your Mac "
                     "awake while it runs.")


class ManagerWindow(QtWidgets.QMainWindow):
    """Settings-style window: a toolbar of panes over a stacked content area."""

    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.setWindowTitle("General")
        self.setUnifiedTitleAndToolBarOnMac(True)
        self.resize(720, 620)
        self.toolbar = QtWidgets.QToolBar("Panes")
        self.toolbar.setMovable(False)
        self.toolbar.setFloatable(False)
        self.toolbar.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self.toolbar.toggleViewAction().setEnabled(False)
        self.addToolBar(self.toolbar)
        self.stack = QtWidgets.QStackedWidget()
        self.setCentralWidget(self.stack)
        self.general = GeneralPane(controller, self)
        self.settings_pane = SettingsPane(controller, self)
        self.users = UsersPane(controller, self)
        self.roles = RolesPane(controller, self)
        self.logs = LogsPane(controller, self)
        self.panes = {"general": self.general, "settings": self.settings_pane, "users": self.users,
                      "roles": self.roles, "logs": self.logs}
        self.pane_actions = {}
        group = QtGui.QActionGroup(self)
        group.setExclusive(True)
        for key, title, icon in PANES:
            action = QtGui.QAction(QtGui.QIcon.fromTheme(icon), title, self)
            action.setCheckable(True)
            action.triggered.connect(lambda _checked=False, pane=key: self.show_pane(pane))
            group.addAction(action)
            self.toolbar.addAction(action)
            self.stack.addWidget(self.panes[key])
            self.pane_actions[key] = action
        close = QtGui.QAction("Close", self)
        close.setShortcut(QtGui.QKeySequence.StandardKey.Close)
        close.triggered.connect(self.close)
        self.addAction(close)
        self.about_action = add_about_menu(self, "SubSpace Server", __version__, ABOUT_DESCRIPTION)
        controller.status_changed.connect(self.update_status)
        controller.busy_changed.connect(lambda _busy: self.update_status(controller.status))
        controller.targets_changed.connect(self.targets_changed)
        self.targets_changed()
        self.show_pane("general")

    def current_pane(self):
        return next(key for key, pane in self.panes.items() if pane is self.stack.currentWidget())

    def show_pane(self, key):
        self.pane_actions[key].setChecked(True)
        self.stack.setCurrentWidget(self.panes[key])
        self.setWindowTitle(dict((pane, title) for pane, title, _icon in PANES)[key])
        if key == "general":
            self.general.reload_info()
        elif hasattr(self.panes[key], "reload"):
            self.panes[key].reload()

    def show_about(self):
        return show_about(self, "SubSpace Server", __version__, ABOUT_DESCRIPTION)

    def present(self, key=None):
        if key:
            self.show_pane(key)
        self.show()
        self.raise_()
        self.activateWindow()

    def targets_changed(self):
        has_target = self.controller.target is not None
        for key in ("settings", "users", "roles", "logs"):
            self.pane_actions[key].setEnabled(has_target)
        self.general.reload_targets()
        if not has_target or self.current_pane() == "general":
            self.show_pane("general")
        else:
            self.show_pane(self.current_pane())

    def update_status(self, status):
        self.general.update_status(status, self.controller.busy)
        self.settings_pane.save_button.setEnabled(not self.controller.busy and self.controller.target is not None)

    def _add_server(self, kind, title):
        path = prompts.choose_directory(self, title)
        if not path:
            return
        try:
            self.controller.add_target(kind, path)
        except (OSError, ValueError) as error:
            logger.warning("Rejected server folder %s: %s", path, error)
            prompts.show_error(self, "This Folder Can’t Be Added", str(error))

    def add_installed_server(self):
        self._add_server(INSTALLED, "Choose a SubSpace Installation Folder")

    def add_development_build(self):
        self._add_server(DEVELOPMENT, "Choose a SubSpace-Server Project Folder")

    def remove_server(self):
        target = self.controller.target
        if target is None:
            return
        if prompts.confirm(self, f"Remove “{target.name}” from SubSpace Server?",
                           "The server is stopped and no longer starts at login. Its files are not deleted.",
                           action="Remove", destructive=True):
            self.controller.remove_target(target)

    def database_command(self, argument):
        try:
            runtime = self.controller.runtime()
        except (OSError, RuntimeError, ValueError) as error:
            prompts.show_error(self, "Unable to Update the Database", str(error))
            return
        title = "Create the Database?" if argument == "--create-db" else "Load Seed Data?"
        action = "Create" if argument == "--create-db" else "Load"
        detail = "A running server is stopped during maintenance and started again afterwards."
        if prompts.confirm(self, title, str(runtime.database_path), detail, action):
            self.controller.database_command(argument, on_success=lambda _output: self.users.reload())
