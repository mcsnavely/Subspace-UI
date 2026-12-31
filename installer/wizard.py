# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import logging
from pathlib import Path
import sys

from PyQt6 import QtCore, QtGui, QtWidgets

from installer.core import InstallOptions, install, installation_destination
from installer.previous_installation import load_previous_installation
from installer.server_properties import (
    PASSWORD_PROPERTIES,
    PROPERTY_DEFAULTS,
    PROPERTY_LABELS,
    default_server_properties,
)
from server_manager.registration import open_manager, register_installation
from utils.about_dialog import show_about
from utils.version import UI_VERSION
from installer.server_property_widgets import (
    create_property_editor,
    property_editor_value,
    set_property_editor_value,
)


logger = logging.getLogger(__name__)


class OperationWorker(QtCore.QThread):
    progress = QtCore.pyqtSignal(int, str)
    succeeded = QtCore.pyqtSignal(object)
    failed = QtCore.pyqtSignal(str)

    def __init__(self, operation, parent):
        super().__init__(parent)
        self.operation = operation

    def run(self):
        try:
            result = self.operation(self.progress.emit)
        except Exception as error:
            logger.exception("Installer operation failed.")
            self.failed.emit(str(error))
        else:
            self.succeeded.emit(result)


def description(text):
    label = QtWidgets.QLabel(text)
    label.setWordWrap(True)
    label.setTextFormat(QtCore.Qt.TextFormat.PlainText)
    return label


class SettingsPage(QtWidgets.QWizardPage):
    def __init__(self):
        super().__init__()
        self.setTitle("Installation folder, administrator and server settings")
        page_layout = QtWidgets.QVBoxLayout(self)
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        content = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(content)
        layout.addWidget(description(
            "Choose a new or empty folder, or an existing SubSpace installation to upgrade. "
            "Stop the existing server and close programs using its database before upgrading."))
        form = QtWidgets.QFormLayout()
        self.directory = QtWidgets.QLineEdit(str(Path.home() / "SubSpace"))
        browse = QtWidgets.QPushButton("Choose folder...")
        browse.clicked.connect(self.browse)
        folder_row = QtWidgets.QHBoxLayout()
        folder_row.addWidget(self.directory)
        folder_row.addWidget(browse)
        folder_label = QtWidgets.QLabel("Installation folder:")
        folder_label.setBuddy(self.directory)
        self.directory.setAccessibleName("Installation folder")
        form.addRow(folder_label, folder_row)
        self.user_id = QtWidgets.QLineEdit()
        self.user_id.setValidator(QtGui.QRegularExpressionValidator(
            QtCore.QRegularExpression("[1-9][0-9]{0,18}"), self.user_id))
        self.first_name = QtWidgets.QLineEdit()
        self.last_name = QtWidgets.QLineEdit()
        self.password = QtWidgets.QLineEdit()
        self.confirm_password = QtWidgets.QLineEdit()
        for field in (self.password, self.confirm_password):
            field.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
        for name, field in (("Administrator user ID:", self.user_id), ("First name:", self.first_name),
                            ("Last name:", self.last_name), ("Password:", self.password),
                            ("Confirm password:", self.confirm_password)):
            form.addRow(name, field)
        layout.addLayout(form)
        layout.addWidget(description(
            "User IDs are numeric in SubSpace. A fresh install creates this sole super administrator. "
            "An upgrade preserves other users and updates this existing super administrator or creates "
            "one if the ID is unused. The server stores a password hash. The client stores "
            "the password in its properties file, readable by your operating-system account; "
            "the installer restricts folder and file permissions. Java 19 or newer must be on PATH."))
        layout.addWidget(description(
            "Set the server's non-database application properties below. Database connection and "
            "JPA properties are managed by the installer and are not editable here."))
        server_group = QtWidgets.QGroupBox("Server properties")
        server_form = QtWidgets.QFormLayout(server_group)
        self.server_property_fields = {}
        for key in PROPERTY_DEFAULTS:
            editor = create_property_editor(key, server_group, installation=True)
            self.server_property_fields[key] = editor
            server_form.addRow(PROPERTY_LABELS[key] + ":", editor)
        self.port = self.server_property_fields["server.port"]
        layout.addWidget(server_group)
        self.previous_installation = description("")
        layout.addWidget(self.previous_installation)
        self._applied_defaults = {}
        self._apply_folder_defaults(self.directory.text(), replace_all=True)
        self.directory.textChanged.connect(self._apply_folder_defaults)
        self.start_at_login = QtWidgets.QCheckBox("Start SubSpace Server at login")
        self.start_at_login.setChecked(sys.platform == "darwin")
        self.start_at_login.setVisible(sys.platform == "darwin")
        layout.addWidget(self.start_at_login)
        if sys.platform == "darwin":
            layout.addWidget(description(
                "The SubSpace Server menu-bar app opens at login and starts this server in the background. "
                "The server stops when you log out. You can change this later from the menu bar."))
        self.error = description("")
        layout.addWidget(self.error)
        layout.addStretch()
        scroll.setWidget(content)
        page_layout.addWidget(scroll)

    def _folder_defaults(self, directory):
        """Form values for directory: an existing installation's settings, or those of a fresh install."""
        defaults = {"user_id": "1000", "first_name": "Admin", "last_name": "User",
                    "password": "", "confirm_password": "",
                    **default_server_properties(Path(directory).expanduser(), 1776)}
        try:
            folder, upgrading = installation_destination(directory)
        except (ValueError, OSError):
            upgrading = False
        if not upgrading:
            self.previous_installation.clear()
            return defaults
        previous = load_previous_installation(folder)
        loaded = {"user_id": previous.user_id, "first_name": previous.first_name, "last_name": previous.last_name,
                  "password": previous.password, "confirm_password": previous.password,
                  **previous.server_properties}
        defaults.update({key: value for key, value in loaded.items() if value})
        self.previous_installation.setText(
            "Settings were loaded from the existing installation in this folder. "
            "Review them before upgrading.")
        return defaults

    def _apply_folder_defaults(self, directory, replace_all=False):
        """Fill the form for directory, keeping any value the user changed from the previous defaults."""
        defaults = self._folder_defaults(directory)
        for name, value in defaults.items():
            if replace_all or self._field_value(name) == self._applied_defaults.get(name):
                self._set_field_value(name, value)
        self._applied_defaults = defaults

    def _field_value(self, name):
        if name in self.server_property_fields:
            return property_editor_value(name, self.server_property_fields[name])
        return getattr(self, name).text()

    def _set_field_value(self, name, value):
        if name in self.server_property_fields:
            set_property_editor_value(name, self.server_property_fields[name], value)
        else:
            getattr(self, name).setText(value)

    def browse(self):
        folder = QtWidgets.QFileDialog.getExistingDirectory(self, "Choose an installation folder",
                                                           self.directory.text())
        if folder:
            self.directory.setText(folder)

    def options(self):
        if not self.directory.text().strip():
            raise ValueError("Choose an installation folder.")
        if not self.user_id.hasAcceptableInput():
            raise ValueError("Administrator user ID must be a positive numeric ID.")
        return InstallOptions(Path(self.directory.text()).expanduser().absolute(),
                              int(self.user_id.text()), self.first_name.text(), self.last_name.text(),
                              self.password.text(), self.port.value(),
                              {key: property_editor_value(key, editor)
                               for key, editor in self.server_property_fields.items()})

    def validatePage(self):
        try:
            options = self.options()
            options.validate()
            if self.password.text() != self.confirm_password.text():
                raise ValueError("The passwords do not match.")
        except (ValueError, OSError) as error:
            self.error.setText(str(error))
            return False
        self.error.clear()
        return True


class ReviewPage(QtWidgets.QWizardPage):
    def __init__(self):
        super().__init__()
        self.setTitle("Verify your installation")
        self.setCommitPage(True)
        self.setButtonText(QtWidgets.QWizard.WizardButton.CommitButton, "Install")
        layout = QtWidgets.QVBoxLayout(self)
        self.summary = description("")
        self.upgrading = False
        layout.addWidget(self.summary)
        layout.addStretch()

    def initializePage(self):
        options = self.wizard().settings.options()
        _, self.upgrading = installation_destination(options.directory)
        server_properties = options.resolved_server_properties()
        settings_summary = "\n".join(
            f"{PROPERTY_LABELS[key]}: "
            f"{'(hidden)' if key in PASSWORD_PROPERTIES else server_properties[key]}"
            for key in PROPERTY_DEFAULTS)
        self.summary.setText(
            f"Folder: {options.directory}\n\n"
            f"Administrator user ID: {options.user_id}\n"
            f"Administrator name: {options.first_name.strip()} {options.last_name.strip()}\n"
            f"Role: super administrator ({'existing users preserved' if self.upgrading else 'the only user'})\n"
            f"Client connects to: 127.0.0.1:{server_properties['server.port']}, "
            f"{'with' if server_properties['useEncryption'] == 'true' else 'without'} encryption\n\n"
            f"Server properties:\n{settings_summary}\n\n"
            "The password is set and is not displayed here. The server will store its hash; "
            "the client will store the password in owner-only properties.\n\n"
            + ("Click Install to upgrade a copy of the database and retain a backup of the original "
               "installation next to this folder. Unsupported migrations stop without replacing it. "
               if self.upgrading else
               "Click Back to edit these entries, or Install to create the database using the "
               "server's init_db_create.sql and init_db_load.sql. ")
            + "Java is not bundled. "
            + ("The server will start now and at every login from the SubSpace Server menu-bar app."
               if self.wizard().settings.start_at_login.isChecked() else
               "No server is started until you start it from the SubSpace Server menu-bar app."))

    def validatePage(self):
        return self.wizard().settings.validatePage()


class InstallPage(QtWidgets.QWizardPage):
    def __init__(self):
        super().__init__()
        self.setTitle("Installing SubSpace")
        self.setFinalPage(True)
        layout = QtWidgets.QVBoxLayout(self)
        self.status = description("")
        self.bar = QtWidgets.QProgressBar()
        layout.addWidget(self.status)
        layout.addWidget(self.bar)
        layout.addStretch()
        self.complete = False
        self.directory = None
        self.upgrading = False

    def isComplete(self):
        return self.complete and not self.wizard().busy

    def initializePage(self):
        self.complete = False
        self.directory = None
        self.bar.setValue(0)
        wizard = self.wizard()
        options = wizard.settings.options()
        self.upgrading = wizard.review.upgrading
        start_at_login = wizard.settings.start_at_login.isChecked()
        wizard.run_operation(lambda progress: wizard.install_and_register(options, progress, self.upgrading,
                                                                          start_at_login),
                             self.installed, self.install_failed)

    def installed(self, result):
        directory, warning = result
        self.directory = directory
        self.complete = True
        self.setTitle("Installation complete")
        self.status.setText(
            f"Installed in {directory}\n\n"
            + ("The existing database was upgraded. A backup of the original installation is next to this folder. "
               if self.upgrading else "The database contains exactly one super administrator. ")
            + (f"{warning}\n\n" if warning else "")
            + "Click Finish to close this installer and open the SubSpace Server menu-bar app, where you "
            "can start, stop and monitor the server, change its settings and open the client.")
        self.wizard().settings.password.clear()
        self.wizard().settings.confirm_password.clear()
        self.completeChanged.emit()

    def install_failed(self, error):
        self.status.setText(f"Installation failed: {error}\n\n"
                            "No partial installation was published. Close this wizard and retry "
                            "after resolving the error. Existing files have not been overwritten.")
        self.wizard().button(QtWidgets.QWizard.WizardButton.CancelButton).setEnabled(True)
        self.completeChanged.emit()

class InstallerWizard(QtWidgets.QWizard):
    def __init__(self, payload, registration=None, opener=None):
        super().__init__()
        self.payload = Path(payload)
        self.registration = registration or register_installation
        self.opener = opener or open_manager
        self.busy = False
        self.worker = None
        self.setWindowTitle("SubSpace Installer")
        self.setWizardStyle(QtWidgets.QWizard.WizardStyle.ModernStyle)
        self.setOption(QtWidgets.QWizard.WizardOption.NoBackButtonOnLastPage)
        # Wizards have no menu bar, so About is offered as an extra button beside Back and Next.
        self.setOption(QtWidgets.QWizard.WizardOption.HaveCustomButton1)
        self.setButtonText(QtWidgets.QWizard.WizardButton.CustomButton1, "About…")
        self.customButtonClicked.connect(self.show_about)
        self.resize(680, 560)
        intro = QtWidgets.QWizardPage()
        intro.setTitle("Welcome to SubSpace")
        layout = QtWidgets.QVBoxLayout(intro)
        layout.addWidget(description(
            "SubSpace is a desktop community application with messaging, chat rooms, "
            "notifications, file sharing and administrator tools, backed by its own Java server.\n\n"
            "This installer contains the server JAR and Python/Qt client. It will install them "
            "in your chosen folder, create or upgrade a colocated SQLite database, and configure "
            "the client to connect to the local server. Python and Qt are bundled; Java is not.\n\n"
            "For an upgrade, stop the server first. Existing data is migrated when safe and the original "
            "installation is kept as a backup. Unsupported database layouts stop the upgrade. "
            "You will review all entries before installation begins."))
        layout.addStretch()
        self.settings = SettingsPage()
        self.review = ReviewPage()
        self.install_page = InstallPage()
        for page in (intro, self.settings, self.review, self.install_page):
            self.addPage(page)

    def show_about(self, _button=None):
        return show_about(self, "SubSpace Installer", UI_VERSION,
                          "Installs or upgrades the SubSpace server and desktop client.")

    def install_and_register(self, options, progress, upgrading, start_at_login):
        directory = install(self.payload, options, progress, upgrading)
        try:
            warning = self.registration(directory, start_at_login)
        except (OSError, RuntimeError, ValueError) as error:
            logger.exception("Unable to register the installation with the SubSpace Server menu-bar app.")
            warning = (f"The SubSpace Server menu-bar app could not be set up: {error}. "
                       "Open SubSpace Server from this folder to add the installation.")
        return directory, warning

    def accept(self):
        directory = self.install_page.directory
        super().accept()
        if directory is None:
            return
        try:
            self.opener(directory)
        except OSError:
            logger.exception("Unable to open the SubSpace Server menu-bar app.")

    def run_operation(self, operation, succeeded, failed):
        self.busy = True
        for button in (QtWidgets.QWizard.WizardButton.BackButton, QtWidgets.QWizard.WizardButton.CancelButton,
                       QtWidgets.QWizard.WizardButton.FinishButton):
            self.button(button).setEnabled(False)
        self.worker = OperationWorker(operation, self)
        self.worker.progress.connect(self.progress)
        self.worker.succeeded.connect(succeeded)
        self.worker.failed.connect(failed)
        self.worker.finished.connect(self.operation_finished)
        self.worker.start()

    @QtCore.pyqtSlot(int, str)
    def progress(self, value, text):
        self.install_page.bar.setValue(value)
        self.install_page.status.setText(text)

    def operation_finished(self):
        self.busy = False
        cancel_button = self.button(QtWidgets.QWizard.WizardButton.CancelButton)
        cancel_button.setEnabled(not self.install_page.complete)
        # QWizard re-shows Cancel whenever it refreshes its buttons, so hide it through the wizard option instead.
        self.setOption(QtWidgets.QWizard.WizardOption.NoCancelButtonOnLastPage, self.install_page.complete)
        self.install_page.completeChanged.emit()

    def reject(self):
        if not self.busy:
            super().reject()

    def closeEvent(self, event):
        if self.busy:
            event.ignore()
        else:
            super().closeEvent(event)

