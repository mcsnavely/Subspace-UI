import logging
import sqlite3

from PyQt5 import QtCore, QtGui, QtWidgets

from installer.runtime_manager import ROLE_BOOLEAN_FIELDS, RuntimeManager, hash_password


logger = logging.getLogger(__name__)


def _label(text):
    label = QtWidgets.QLabel(text)
    label.setWordWrap(True)
    label.setTextFormat(QtCore.Qt.PlainText)
    return label


class UserEditorDialog(QtWidgets.QDialog):
    def __init__(self, roles, existing=None, parent=None):
        super().__init__(parent)
        self.existing = existing or {}
        self.setWindowTitle("Edit user" if existing else "Add user")
        self.resize(520, 600)
        layout = QtWidgets.QVBoxLayout(self)
        form = QtWidgets.QFormLayout()
        self.first_name = QtWidgets.QLineEdit(str(self.existing.get("firstName", "")))
        self.last_name = QtWidgets.QLineEdit(str(self.existing.get("lastName", "")))
        self.password = QtWidgets.QLineEdit()
        self.password.setEchoMode(QtWidgets.QLineEdit.Password)
        self.password.setPlaceholderText("Leave blank to keep the current password" if existing else "Required")
        self.ip_address = QtWidgets.QLineEdit(str(self.existing.get("ipAddress", "")))
        for label, field in (("First name", self.first_name), ("Last name", self.last_name),
                             ("Password", self.password), ("IP address", self.ip_address)):
            form.addRow(label, field)
        layout.addLayout(form)

        flags = QtWidgets.QGroupBox("Account status")
        flag_layout = QtWidgets.QVBoxLayout(flags)
        self.exclude_lookup = QtWidgets.QCheckBox("Hide from user lookup")
        self.banned = QtWidgets.QCheckBox("Banned")
        self.blacklisted = QtWidgets.QCheckBox("Blacklisted")
        for field, key in ((self.exclude_lookup, "excludeFromLookup"),
                           (self.banned, "banned"), (self.blacklisted, "blackListed")):
            field.setChecked(bool(self.existing.get(key, False)))
            flag_layout.addWidget(field)
        layout.addWidget(flags)

        role_group = QtWidgets.QGroupBox("Assigned roles")
        role_layout = QtWidgets.QVBoxLayout(role_group)
        scroll = QtWidgets.QScrollArea(role_group)
        scroll.setWidgetResizable(True)
        role_body = QtWidgets.QWidget()
        role_body_layout = QtWidgets.QVBoxLayout(role_body)
        assigned = {str(role_id) for role_id in self.existing.get("assignedRoleIds", [])}
        self.role_checks = []
        for role in roles:
            role_id = str(role["id"])
            check = QtWidgets.QCheckBox(str(role["role"].get("name") or role["property_name"]))
            check.setProperty("roleId", role_id)
            check.setChecked(role_id in assigned)
            role_body_layout.addWidget(check)
            self.role_checks.append(check)
        if not roles:
            role_body_layout.addWidget(_label("No roles are available yet."))
        role_body_layout.addStretch()
        scroll.setWidget(role_body)
        role_layout.addWidget(scroll)
        layout.addWidget(role_group, 1)

        self.error = _label("")
        self.error.setStyleSheet("color: #b3261e")
        layout.addWidget(self.error)
        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Save | QtWidgets.QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.user = None

    def accept(self):
        first = self.first_name.text().strip()
        last = self.last_name.text().strip()
        if not first or not last:
            self.error.setText("Enter both a first and last name.")
            return
        password = self.password.text().strip()
        password_hash = str(self.existing.get("passwordHash", ""))
        if password:
            password_hash = hash_password(password)
        elif not password_hash:
            self.error.setText("A password is required for a new user.")
            return
        self.user = dict(self.existing)
        self.user.update({
            "firstName": first,
            "lastName": last,
            "passwordHash": password_hash,
            "ipAddress": self.ip_address.text().strip(),
            "firstLogIn": str(self.existing.get("firstLogIn") or ""),
            "lastLogIn": str(self.existing.get("lastLogIn") or ""),
            "excludeFromLookup": self.exclude_lookup.isChecked(),
            "banned": self.banned.isChecked(),
            "blackListed": self.blacklisted.isChecked(),
            "assignedRoleIds": [check.property("roleId") for check in self.role_checks if check.isChecked()],
        })
        super().accept()


class RoleEditorDialog(QtWidgets.QDialog):
    def __init__(self, existing=None, parent=None):
        super().__init__(parent)
        self.existing = dict(existing or {})
        self.setWindowTitle("Edit role" if existing else "Add role")
        self.resize(660, 700)
        layout = QtWidgets.QVBoxLayout(self)
        form = QtWidgets.QFormLayout()
        self.name = QtWidgets.QLineEdit(str(self.existing.get("name", "")))
        self.date_created = QtWidgets.QLineEdit(str(self.existing.get("dateCreated", "")))
        form.addRow("Role name", self.name)
        form.addRow("Date created", self.date_created)
        layout.addLayout(form)

        permissions = QtWidgets.QGroupBox("Permissions")
        grid = QtWidgets.QGridLayout(permissions)
        self.permission_checks = {}
        labels = {
            "enabled": "Role enabled",
            "superAdmin": "Super administrator",
            "viewProps": "View system properties",
            "editProps": "Edit system properties",
            "viewFeeds": "View message boards",
            "subscribeFeeds": "Subscribe to message boards",
            "viewMessages": "View messages",
            "postMessages": "Post messages",
            "viewUsers": "View users",
            "chatRooms": "Chat rooms",
            "sixDegrees": "Six Degrees",
            "userLookup": "Search for users",
            "allPlugins": "Access all plugins",
            "connectRemotely": "Connect remotely",
            "limitConnTime": "Limit connection time",
            "limitDailyConns": "Limit daily connections",
        }
        for index, key in enumerate(ROLE_BOOLEAN_FIELDS):
            check = QtWidgets.QCheckBox(labels.get(key, key))
            check.setChecked(bool(self.existing.get(key, key == "enabled")))
            grid.addWidget(check, index // 2, index % 2)
            self.permission_checks[key] = check
        layout.addWidget(permissions)

        limits = QtWidgets.QGroupBox("Connection limits and plugins")
        limits_form = QtWidgets.QFormLayout(limits)
        self.minutes_limit = QtWidgets.QLineEdit(str(self.existing.get("minutesLimit", "")))
        self.minutes_left = QtWidgets.QLineEdit(str(self.existing.get("minutesLeft", "")))
        self.daily_limit = QtWidgets.QLineEdit(str(self.existing.get("maxDailyConns", "")))
        self.plugins = QtWidgets.QLineEdit(
            ", ".join(str(plugin) for plugin in self.existing.get("accessiblePluginIds", [])))
        self.plugins.setPlaceholderText("Plugin IDs separated by commas")
        limits_form.addRow("Connection time limit (minutes)", self.minutes_limit)
        limits_form.addRow("Connection time remaining", self.minutes_left)
        limits_form.addRow("Maximum daily connections", self.daily_limit)
        limits_form.addRow("Accessible plugin IDs", self.plugins)
        layout.addWidget(limits)
        self.error = _label("")
        self.error.setStyleSheet("color: #b3261e")
        layout.addWidget(self.error)
        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Save | QtWidgets.QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.role = None

    def accept(self):
        name = self.name.text().strip()
        if not name:
            self.error.setText("Enter a role name.")
            return
        self.role = dict(self.existing)
        self.role.update({key: check.isChecked() for key, check in self.permission_checks.items()})
        self.role.update({
            "name": name,
            "dateCreated": self.date_created.text().strip(),
            "minutesLimit": self.minutes_limit.text().strip(),
            "minutesLeft": self.minutes_left.text().strip(),
            "maxDailyConns": self.daily_limit.text().strip(),
            "accessiblePluginIds": [item.strip() for item in self.plugins.text().split(",") if item.strip()],
        })
        super().accept()


class ServerLauncher(QtWidgets.QDialog):
    def __init__(self, directory, worker_factory, server_start_fn, client_start_fn):
        super().__init__()
        self.directory = directory
        self.worker_factory = worker_factory
        self.server_start_fn = server_start_fn
        self.client_start_fn = client_start_fn
        self.manager = RuntimeManager(directory, start_server_fn=server_start_fn)
        self.started_process = None
        self.worker = None
        self.setWindowTitle("SubSpace Server Launcher")
        self.resize(920, 680)
        layout = QtWidgets.QVBoxLayout(self)
        self.status = _label("Manage your local SubSpace server.")
        self.status.setObjectName("launcher_status")
        layout.addWidget(self.status)

        self.tabs = QtWidgets.QTabWidget()
        layout.addWidget(self.tabs, 1)
        self._create_overview_tab()
        self._create_settings_tab()
        self._create_users_tab()
        self._create_roles_tab()
        self._create_logs_tab()
        self.tabs.currentChanged.connect(self._tab_changed)
        self.update_dashboard()

    def _create_overview_tab(self):
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        layout.addWidget(_label(
            "Control your installed server, initialize its database, and open the SubSpace client. "
            "The server continues running when this window closes."))
        self.runtime_summary = QtWidgets.QLabel()
        self.runtime_summary.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        self.runtime_summary.setWordWrap(True)
        layout.addWidget(self.runtime_summary)

        server_group = QtWidgets.QGroupBox("Server")
        server_layout = QtWidgets.QHBoxLayout(server_group)
        self.start_button = QtWidgets.QPushButton("Start server")
        self.stop_button = QtWidgets.QPushButton("Stop server")
        self.restart_button = QtWidgets.QPushButton("Restart server")
        self.start_button.clicked.connect(self.start)
        self.stop_button.clicked.connect(self.stop)
        self.restart_button.clicked.connect(self.restart)
        for button in (self.start_button, self.stop_button, self.restart_button):
            server_layout.addWidget(button)
        layout.addWidget(server_group)

        database_group = QtWidgets.QGroupBox("Database")
        database_layout = QtWidgets.QHBoxLayout(database_group)
        self.create_database_button = QtWidgets.QPushButton("Create database")
        self.load_database_button = QtWidgets.QPushButton("Load seed data")
        self.create_database_button.clicked.connect(lambda: self.database_command("--create-db"))
        self.load_database_button.clicked.connect(lambda: self.database_command("--load-db"))
        database_layout.addWidget(self.create_database_button)
        database_layout.addWidget(self.load_database_button)
        layout.addWidget(database_group)

        self.client_button = QtWidgets.QPushButton("Open client")
        self.client_button.setDefault(True)
        self.client_button.clicked.connect(self.client)
        layout.addWidget(self.client_button, 0, QtCore.Qt.AlignLeft)
        help_group = QtWidgets.QGroupBox("Getting started")
        help_layout = QtWidgets.QVBoxLayout(help_group)
        help_layout.addWidget(_label(
            "For a new database, create it first, then load the seed data. Add or edit users and "
            "roles from their tabs. Server settings take effect the next time the server starts."))
        layout.addWidget(help_group)
        layout.addStretch()
        self.tabs.addTab(page, "Overview")

    def _create_settings_tab(self):
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        layout.addWidget(_label(
            "Changes are saved to this installation's server settings. The client connection "
            "settings are kept separately."))
        form = QtWidgets.QFormLayout()
        self.log_level = QtWidgets.QComboBox()
        self.log_level.addItems(["trace", "debug", "info", "warn", "error"])
        self.max_log_size = QtWidgets.QLineEdit()
        self.max_log_size.setValidator(QtGui.QRegularExpressionValidator(
            QtCore.QRegularExpression("[1-9][0-9]{0,9}"), self.max_log_size))
        self.max_log_size.setPlaceholderText("Positive number of bytes")
        self.encryption = QtWidgets.QComboBox()
        self.encryption.addItem("Enabled", "true")
        self.encryption.addItem("Disabled", "false")
        self.max_age = QtWidgets.QLineEdit()
        self.cleanup_interval = QtWidgets.QLineEdit()
        for field in (self.max_age, self.cleanup_interval):
            field.setValidator(QtGui.QRegularExpressionValidator(
                QtCore.QRegularExpression("[1-9][0-9]*"), field))
            field.setPlaceholderText("Positive number of milliseconds")
        self.port = QtWidgets.QSpinBox()
        self.port.setRange(1, 65535)
        form.addRow("Root log level", self.log_level)
        form.addRow("Maximum log size (bytes)", self.max_log_size)
        form.addRow("Maximum message age (ms)", self.max_age)
        form.addRow("Cleanup interval (ms)", self.cleanup_interval)
        form.addRow("Server port", self.port)
        form.addRow("Encrypted connections", self.encryption)
        layout.addLayout(form)
        self.save_settings_button = QtWidgets.QPushButton("Save settings")
        self.save_settings_button.clicked.connect(self.save_settings)
        layout.addWidget(self.save_settings_button, 0, QtCore.Qt.AlignLeft)
        layout.addStretch()
        self.tabs.addTab(page, "Settings")
        self._load_settings()

    def _load_settings(self):
        try:
            values = self.manager.read_properties()
            self.log_level.setCurrentText(values["logging.level.root"].lower())
            self.max_log_size.setText(values["logging.max-size-bytes"])
            self.max_age.setText(values["tosser.maxAgeMillis"])
            self.cleanup_interval.setText(values["tosser.cleanupIntervalMillis"])
            self.port.setValue(int(values["server.port"]))
            self.encryption.setCurrentIndex(0 if values["useEncryption"].lower() == "true" else 1)
        except (OSError, ValueError, KeyError) as error:
            logger.exception("Unable to load installed server settings.")
            self.status.setText(f"Unable to load server settings: {error}")

    def _create_users_tab(self):
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        layout.addWidget(_label("Add, edit, or remove accounts and assign their roles. Passwords are never displayed."))
        self.users_table = QtWidgets.QTableWidget(0, 4)
        self.users_table.setHorizontalHeaderLabels(["ID", "Name", "Roles", "Status"])
        self.users_table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.users_table.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.users_table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.users_table.horizontalHeader().setStretchLastSection(True)
        self.users_table.itemSelectionChanged.connect(self._update_user_actions)
        layout.addWidget(self.users_table, 1)
        actions = QtWidgets.QHBoxLayout()
        self.add_user_button = QtWidgets.QPushButton("Add user")
        self.edit_user_button = QtWidgets.QPushButton("Edit selected")
        self.delete_user_button = QtWidgets.QPushButton("Delete selected")
        self.add_user_button.clicked.connect(self.add_user)
        self.edit_user_button.clicked.connect(self.edit_user)
        self.delete_user_button.clicked.connect(self.delete_user)
        for button in (self.add_user_button, self.edit_user_button, self.delete_user_button):
            actions.addWidget(button)
        actions.addStretch()
        layout.addLayout(actions)
        self.tabs.addTab(page, "Users")

    def _create_roles_tab(self):
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        layout.addWidget(_label("Define role permissions and optional connection limits."))
        self.roles_table = QtWidgets.QTableWidget(0, 4)
        self.roles_table.setHorizontalHeaderLabels(["ID", "Role", "Enabled", "Super administrator"])
        self.roles_table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.roles_table.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.roles_table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.roles_table.horizontalHeader().setStretchLastSection(True)
        self.roles_table.itemSelectionChanged.connect(self._update_role_actions)
        layout.addWidget(self.roles_table, 1)
        actions = QtWidgets.QHBoxLayout()
        self.add_role_button = QtWidgets.QPushButton("Add role")
        self.edit_role_button = QtWidgets.QPushButton("Edit selected")
        self.delete_role_button = QtWidgets.QPushButton("Delete selected")
        self.add_role_button.clicked.connect(self.add_role)
        self.edit_role_button.clicked.connect(self.edit_role)
        self.delete_role_button.clicked.connect(self.delete_role)
        for button in (self.add_role_button, self.edit_role_button, self.delete_role_button):
            actions.addWidget(button)
        actions.addStretch()
        layout.addLayout(actions)
        self.tabs.addTab(page, "Roles")

    def _create_logs_tab(self):
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        bar = QtWidgets.QHBoxLayout()
        bar.addWidget(_label("Display:"))
        self.log_mode = QtWidgets.QComboBox()
        self.log_mode.addItem("Latest 500 lines", False)
        self.log_mode.addItem("Full log", True)
        self.log_mode.currentIndexChanged.connect(self.load_logs)
        bar.addWidget(self.log_mode)
        bar.addStretch()
        layout.addLayout(bar)
        self.log_view = QtWidgets.QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setLineWrapMode(QtWidgets.QPlainTextEdit.NoWrap)
        layout.addWidget(self.log_view, 1)
        self.tabs.addTab(page, "Logs")

    def _tab_changed(self, index):
        if self.tabs.tabText(index) == "Users":
            self.load_users()
        elif self.tabs.tabText(index) == "Roles":
            self.load_roles()
        elif self.tabs.tabText(index) == "Logs":
            self.load_logs()

    def update_dashboard(self):
        try:
            state, pid, managed = self.manager.status()
            if (state == "stopped" and self.started_process is not None
                    and not hasattr(self.started_process, "poll")):
                state, pid, managed = "running", self.started_process.pid, True
            properties = self.manager.read_properties()
            management = f"PID {pid}" if pid else ("Not managed by this launcher" if state == "running" else "—")
            self.runtime_summary.setText(
                f"Status: {state.title()} ({management})\n"
                f"Server: {self.manager.server_jar}\n"
                f"Database: {self.manager.database_path}\n"
                f"Settings: {self.manager.properties_path}\n"
                f"Port: {properties['server.port']}    "
                f"Log level: {properties['logging.level.root']}    "
                f"Logs: {self.directory}/server.log")
            self.start_button.setEnabled(state == "stopped" and self.worker is None)
            self.stop_button.setEnabled(state == "running" and managed and self.worker is None)
            self.restart_button.setEnabled(state == "running" and managed and self.worker is None)
            if state == "running" and not managed:
                self.status.setText("A server is already listening on this port, but this launcher cannot safely stop it.")
        except (OSError, ValueError, RuntimeError) as error:
            logger.exception("Unable to read installed server status.")
            self.status.setText(f"Unable to read server status: {error}")
            self.start_button.setEnabled(False)
            self.stop_button.setEnabled(False)
            self.restart_button.setEnabled(False)

    def _run(self, operation, success):
        if self.worker is not None:
            return
        self._set_actions_enabled(False)
        self.worker = self.worker_factory(operation, self)
        self.worker.progress.connect(lambda _value, text: self.status.setText(text))
        self.worker.succeeded.connect(success)
        self.worker.failed.connect(self._operation_failed)
        self.worker.finished.connect(self._operation_finished)
        self.worker.start()

    def _set_actions_enabled(self, enabled):
        for name in ("start_button", "stop_button", "restart_button", "create_database_button",
                     "load_database_button", "save_settings_button", "add_user_button", "edit_user_button",
                     "delete_user_button", "add_role_button", "edit_role_button", "delete_role_button"):
            button = getattr(self, name, None)
            if button is not None:
                button.setEnabled(enabled)

    def _operation_failed(self, error):
        logger.error("Server launcher operation failed: %s", error)
        self.status.setText(f"Operation failed: {error}")

    def _operation_finished(self):
        self.worker = None
        self._set_actions_enabled(True)
        self.update_dashboard()
        self._update_user_actions()
        self._update_role_actions()

    def start(self):
        self._run(lambda progress: self.manager.start(progress), self._server_started)

    def _server_started(self, process):
        self.started_process = process
        self.status.setText(f"Server is ready (PID {process.pid}). Log: {self.directory}/server.log")

    def _server_stopped(self, _result):
        self.started_process = None
        self.status.setText("Server stopped.")

    def stop(self):
        self._run(lambda progress: (progress(0, "Stopping server"), self.manager.stop())[1],
                  self._server_stopped)

    def restart(self):
        self._run(lambda progress: self.manager.restart(progress), self._server_started)

    def database_command(self, argument):
        label = "create the database schema" if argument == "--create-db" else "load the server's seed data"
        answer = QtWidgets.QMessageBox.question(
            self, "Confirm database operation",
            f"This will {label} in:\n{self.manager.database_path}\n\nContinue?",
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No, QtWidgets.QMessageBox.No)
        if answer != QtWidgets.QMessageBox.Yes:
            return

        def complete(output):
            self.status.setText(f"Database operation complete. Log: {self.directory}/server.log")
            if output:
                self.log_view.setPlainText(output)

        self._run(lambda progress: self.manager.database_command(argument, progress), complete)

    def save_settings(self):
        values = {
            "logging.level.root": self.log_level.currentText(),
            "logging.max-size-bytes": self.max_log_size.text(),
            "tosser.maxAgeMillis": self.max_age.text(),
            "tosser.cleanupIntervalMillis": self.cleanup_interval.text(),
            "server.port": str(self.port.value()),
            "useEncryption": self.encryption.currentData(),
        }
        try:
            saved = self.manager.save_properties(values)
        except (OSError, ValueError) as error:
            self.status.setText(f"Settings not saved: {error}")
            return
        warning = ""
        if int(saved["tosser.cleanupIntervalMillis"]) >= int(saved["tosser.maxAgeMillis"]):
            warning = " Recommended: cleanup interval should be less than message max age."
        state, _, managed = self.manager.status()
        if state == "running":
            if not managed:
                self.status.setText("Settings saved. Restart the server manually to apply them." + warning)
                return
            answer = QtWidgets.QMessageBox.question(
                self, "Restart server",
                "Settings are saved. Restart the running server now to apply them?",
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No, QtWidgets.QMessageBox.Yes)
            if answer == QtWidgets.QMessageBox.Yes:
                self._run(lambda progress: self.manager.restart(progress),
                          lambda process: self.status.setText(
                              f"Settings saved and server restarted (PID {process.pid}).{warning}"))
                return
            self.status.setText("Settings saved. Restart the server later to apply them." + warning)
        else:
            self.status.setText("Settings saved. They will be used the next time the server starts." + warning)
        self._load_settings()
        self.update_dashboard()

    def client(self):
        try:
            self.client_start_fn(self.directory)
            self.status.setText("SubSpace client opened.")
        except OSError as error:
            logger.exception("Installed client launch failed.")
            self.status.setText(f"Client launch failed: {error}")

    def _selected_id(self, table):
        items = table.selectedItems()
        return int(items[0].data(QtCore.Qt.UserRole)) if items else None

    def load_users(self):
        try:
            self._user_records = self.manager.users()
            roles = self.manager.roles()
            role_names = {str(role["id"]): str(role["role"].get("name") or role["property_name"])
                          for role in roles}
            self.users_table.setRowCount(len(self._user_records))
            for row, entry in enumerate(self._user_records):
                user = entry["user"]
                assigned = [role_names.get(str(role_id), str(role_id))
                            for role_id in user.get("assignedRoleIds", [])]
                name = f"{user.get('firstName', '')} {user.get('lastName', '')}".strip()
                state = ", ".join(label for key, label in
                                  (("banned", "Banned"), ("blackListed", "Blacklisted"))
                                  if user.get(key))
                for column, value in enumerate((entry["id"], name, ", ".join(assigned), state or "Active")):
                    item = QtWidgets.QTableWidgetItem(str(value))
                    item.setData(QtCore.Qt.UserRole, entry["id"])
                    self.users_table.setItem(row, column, item)
            self.users_table.resizeColumnsToContents()
            self._update_user_actions()
        except (OSError, sqlite3.Error, ValueError, RuntimeError) as error:
            self.status.setText(f"Unable to load users: {error}")

    def _update_user_actions(self):
        selected = self._selected_id(self.users_table) is not None
        self.edit_user_button.setEnabled(selected and self.worker is None)
        self.delete_user_button.setEnabled(selected and self.worker is None)

    def _with_server_stopped(self, action):
        state, _, managed = self.manager.status()
        if state == "running" and not managed:
            raise RuntimeError("The server is running outside this launcher and cannot be safely stopped.")
        if state == "running":
            self.manager.stop()
        try:
            return action()
        finally:
            if state == "running":
                self.manager.start(lambda _value, _text: None)

    def add_user(self):
        self._edit_user(None)

    def edit_user(self):
        property_id = self._selected_id(self.users_table)
        entry = next((item for item in self._user_records if item["id"] == property_id), None)
        if entry:
            self._edit_user(entry)

    def _edit_user(self, entry):
        try:
            roles = self.manager.roles()
        except (OSError, sqlite3.Error, ValueError) as error:
            self.status.setText(f"Unable to load roles: {error}")
            return
        dialog = UserEditorDialog(roles, entry["user"] if entry else None, self)
        if dialog.exec_() == QtWidgets.QDialog.Accepted:
            property_id = entry["id"] if entry else None
            self._run(lambda _progress: self._with_server_stopped(
                lambda: self.manager.save_user(property_id, dialog.user)),
                lambda _result: (self.status.setText("User saved."), self.load_users()))

    def delete_user(self):
        property_id = self._selected_id(self.users_table)
        entry = next((item for item in self._user_records if item["id"] == property_id), None)
        if entry is None:
            return
        name = f"{entry['user'].get('firstName', '')} {entry['user'].get('lastName', '')}".strip()
        answer = QtWidgets.QMessageBox.question(
            self, "Delete user", f"Delete {name}?", QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
            QtWidgets.QMessageBox.No)
        if answer == QtWidgets.QMessageBox.Yes:
            self._run(lambda _progress: self._with_server_stopped(
                lambda: self.manager.delete_user(property_id)),
                lambda _result: (self.status.setText("User deleted."), self.load_users()))

    def load_roles(self):
        try:
            self._role_records = self.manager.roles()
            self.roles_table.setRowCount(len(self._role_records))
            for row, entry in enumerate(self._role_records):
                role = entry["role"]
                for column, value in enumerate((entry["id"], role.get("name", entry["property_name"]),
                                                bool(role.get("enabled", False)),
                                                bool(role.get("superAdmin", False)))):
                    item = QtWidgets.QTableWidgetItem(str(value))
                    item.setData(QtCore.Qt.UserRole, entry["id"])
                    self.roles_table.setItem(row, column, item)
            self.roles_table.resizeColumnsToContents()
            self._update_role_actions()
        except (OSError, sqlite3.Error, ValueError, RuntimeError) as error:
            self.status.setText(f"Unable to load roles: {error}")

    def _update_role_actions(self):
        selected = self._selected_id(self.roles_table) is not None
        self.edit_role_button.setEnabled(selected and self.worker is None)
        self.delete_role_button.setEnabled(selected and self.worker is None)

    def add_role(self):
        self._edit_role(None)

    def edit_role(self):
        property_id = self._selected_id(self.roles_table)
        entry = next((item for item in self._role_records if item["id"] == property_id), None)
        if entry:
            self._edit_role(entry)

    def _edit_role(self, entry):
        dialog = RoleEditorDialog(entry["role"] if entry else None, self)
        if dialog.exec_() == QtWidgets.QDialog.Accepted:
            property_id = entry["id"] if entry else None
            self._run(lambda _progress: self._with_server_stopped(
                lambda: self.manager.save_role(property_id, dialog.role)),
                lambda _result: (self.status.setText("Role saved."), self.load_roles()))

    def delete_role(self):
        property_id = self._selected_id(self.roles_table)
        entry = next((item for item in self._role_records if item["id"] == property_id), None)
        if entry is None:
            return
        name = str(entry["role"].get("name") or entry["property_name"])
        answer = QtWidgets.QMessageBox.question(
            self, "Delete role", f"Delete role '{name}'?", QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
            QtWidgets.QMessageBox.No)
        if answer == QtWidgets.QMessageBox.Yes:
            self._run(lambda _progress: self._with_server_stopped(
                lambda: self.manager.delete_role(property_id)),
                lambda _result: (self.status.setText("Role deleted."), self.load_roles()))

    def load_logs(self, *_):
        try:
            self.log_view.setPlainText(self.manager.logs(full=bool(self.log_mode.currentData())))
            self.log_view.moveCursor(QtGui.QTextCursor.End)
        except RuntimeError as error:
            self.status.setText(f"Unable to load logs: {error}")

    def reject(self):
        if self.worker is None or not self.worker.isRunning():
            super().reject()

    def closeEvent(self, event):
        if self.worker is not None and self.worker.isRunning():
            event.ignore()
        else:
            super().closeEvent(event)
