import logging
from pathlib import Path

from PyQt5 import QtCore, QtGui, QtWidgets

from installer.core import InstallOptions, install
from installer.launch import start_client, start_server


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
    label.setTextFormat(QtCore.Qt.PlainText)
    return label


class SettingsPage(QtWidgets.QWizardPage):
    def __init__(self):
        super().__init__()
        self.setTitle("Installation folder and administrator")
        layout = QtWidgets.QVBoxLayout(self)
        layout.addWidget(description(
            "Choose a new or empty folder. The server JAR, SQLite database, client executable, "
            "client source and configuration will all be installed there. No existing files are replaced."))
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
        self.user_id = QtWidgets.QLineEdit("1000")
        self.user_id.setValidator(QtGui.QRegularExpressionValidator(
            QtCore.QRegularExpression("[1-9][0-9]{0,18}"), self.user_id))
        self.first_name = QtWidgets.QLineEdit("Admin")
        self.last_name = QtWidgets.QLineEdit("User")
        self.password = QtWidgets.QLineEdit()
        self.confirm_password = QtWidgets.QLineEdit()
        for field in (self.password, self.confirm_password):
            field.setEchoMode(QtWidgets.QLineEdit.Password)
        self.port = QtWidgets.QSpinBox()
        self.port.setRange(1024, 65535)
        self.port.setValue(1776)
        for name, field in (("Administrator user ID:", self.user_id), ("First name:", self.first_name),
                            ("Last name:", self.last_name), ("Password:", self.password),
                            ("Confirm password:", self.confirm_password), ("Server port:", self.port)):
            form.addRow(name, field)
        layout.addLayout(form)
        layout.addWidget(description(
            "User IDs are numeric in SubSpace. This account will be the only database user and "
            "will have the super-admin role. The server stores a password hash. The client stores "
            "the password in its properties file, readable by your operating-system account; "
            "the installer restricts folder and file permissions. Java 19 or newer must be on PATH."))
        self.error = description("")
        layout.addWidget(self.error)
        layout.addStretch()

    def browse(self):
        folder = QtWidgets.QFileDialog.getExistingDirectory(self, "Choose an empty installation folder",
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
                              self.password.text(), self.port.value())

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
        self.setButtonText(QtWidgets.QWizard.CommitButton, "Install")
        layout = QtWidgets.QVBoxLayout(self)
        self.summary = description("")
        layout.addWidget(self.summary)
        layout.addStretch()

    def initializePage(self):
        options = self.wizard().settings.options()
        self.summary.setText(
            f"Folder: {options.directory}\n\n"
            f"Administrator user ID: {options.user_id}\n"
            f"Administrator name: {options.first_name.strip()} {options.last_name.strip()}\n"
            f"Role: super administrator (the only user)\n"
            f"Client connects to: 127.0.0.1:{options.port}, with encryption\n\n"
            "The password is set and is not displayed here. The server will store its hash; "
            "the client will store the password in owner-only properties.\n\n"
            "Click Back to edit these entries, or Install to create the database using the "
            "server's init_db_create.sql and init_db_load.sql. Java is not bundled. "
            "No server is started until you explicitly choose to launch it after installation.")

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
        self.launch_button = QtWidgets.QPushButton("Start server and client")
        self.server_button = QtWidgets.QPushButton("Start server only")
        self.launch_button.clicked.connect(lambda: self.launch(True))
        self.server_button.clicked.connect(lambda: self.launch(False))
        layout.addWidget(self.status)
        layout.addWidget(self.bar)
        layout.addWidget(self.launch_button)
        layout.addWidget(self.server_button)
        layout.addStretch()
        self.complete = False
        self.directory = None
        self.server_process = None

    def isComplete(self):
        return self.complete and not self.wizard().busy

    def initializePage(self):
        self.complete = False
        self.directory = None
        self.launch_button.hide()
        self.server_button.hide()
        self.bar.setValue(0)
        wizard = self.wizard()
        options = wizard.settings.options()
        wizard.run_operation(lambda progress: install(wizard.payload, options, progress),
                             self.installed, self.install_failed)

    def installed(self, directory):
        self.directory = directory
        self.complete = True
        self.setTitle("Installation complete")
        self.status.setText(
            f"Installed in {directory}\n\n"
            "The database contains exactly one super administrator. Start the server and client "
            "now, or click Finish and launch SubSpace-client later. Its --server option opens "
            "the server launcher. No background service was installed. The server keeps running "
            "if you close the installer or client; stop it using the PID reported at launch.")
        self.wizard().settings.password.clear()
        self.wizard().settings.confirm_password.clear()
        self.launch_button.show()
        self.server_button.show()
        self.completeChanged.emit()

    def install_failed(self, error):
        self.status.setText(f"Installation failed: {error}\n\n"
                            "No partial installation was published. Close this wizard and retry "
                            "after resolving the error. Existing files have not been overwritten.")
        self.wizard().button(QtWidgets.QWizard.CancelButton).setEnabled(True)
        self.completeChanged.emit()

    def launch(self, client):
        self.launch_button.setEnabled(False)
        self.server_button.setEnabled(False)

        def launched(process):
            self.server_process = process
            self.status.setText(f"Server is ready (PID {process.pid}). Log: {self.directory / 'server.log'}")
            if client:
                try:
                    start_client(self.directory)
                except OSError as error:
                    logger.exception("Installed client launch failed.")
                    self.status.setText(f"Server is ready (PID {process.pid}), but client launch failed: {error}")
            self.completeChanged.emit()

        def failed(error):
            self.status.setText(f"Launch failed: {error}. The installation remains intact.")
            self.launch_button.setEnabled(True)
            self.server_button.setEnabled(True)
            self.completeChanged.emit()

        self.wizard().run_operation(lambda progress: start_server(self.directory, progress),
                                    launched, failed)


class InstallerWizard(QtWidgets.QWizard):
    def __init__(self, payload):
        super().__init__()
        self.payload = Path(payload)
        self.busy = False
        self.worker = None
        self.setWindowTitle("SubSpace Installer")
        self.setWizardStyle(QtWidgets.QWizard.ModernStyle)
        self.resize(680, 560)
        intro = QtWidgets.QWizardPage()
        intro.setTitle("Welcome to SubSpace")
        layout = QtWidgets.QVBoxLayout(intro)
        layout.addWidget(description(
            "SubSpace is a desktop community application with messaging, chat rooms, "
            "notifications, file sharing and administrator tools, backed by its own Java server.\n\n"
            "This installer contains the server JAR and Python/Qt client. It will install them "
            "in your chosen folder, create a colocated SQLite database from the bundled SQL "
            "scripts, replace the seed login with your sole super-admin account, and configure "
            "the client to connect to the local server. Python and Qt are bundled; Java is not.\n\n"
            "This is a fresh installation only. Existing databases and files are never overwritten. "
            "You will review all entries before installation begins."))
        layout.addStretch()
        self.settings = SettingsPage()
        self.review = ReviewPage()
        self.install_page = InstallPage()
        for page in (intro, self.settings, self.review, self.install_page):
            self.addPage(page)

    def run_operation(self, operation, succeeded, failed):
        self.busy = True
        for button in (QtWidgets.QWizard.BackButton, QtWidgets.QWizard.CancelButton,
                       QtWidgets.QWizard.FinishButton):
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
        self.button(QtWidgets.QWizard.CancelButton).setEnabled(not self.install_page.complete)
        self.install_page.completeChanged.emit()

    def reject(self):
        if not self.busy:
            super().reject()

    def closeEvent(self, event):
        if self.busy:
            event.ignore()
        else:
            super().closeEvent(event)


class ServerLauncher(QtWidgets.QDialog):
    def __init__(self, directory):
        super().__init__()
        self.directory = Path(directory)
        self.worker = None
        self.setWindowTitle("SubSpace Server Launcher")
        layout = QtWidgets.QVBoxLayout(self)
        self.status = description(
            "Start the installed server. Java must be available. The server continues running "
            "after this window closes; no system service is installed.")
        self.start_button = QtWidgets.QPushButton("Start server")
        self.start_button.clicked.connect(self.start)
        self.client_button = QtWidgets.QPushButton("Open client")
        self.client_button.clicked.connect(self.client)
        layout.addWidget(self.status)
        layout.addWidget(self.start_button)
        layout.addWidget(self.client_button)
        self.resize(540, 220)

    def start(self):
        self.start_button.setEnabled(False)
        self.worker = OperationWorker(
            lambda progress: start_server(self.directory, progress), self)
        self.worker.progress.connect(lambda value, text: self.status.setText(text))
        self.worker.succeeded.connect(
            lambda process: self.status.setText(f"Server is ready (PID {process.pid}). "
                                                f"Log: {self.directory / 'server.log'}"))
        self.worker.failed.connect(self.failed)
        self.worker.start()

    def failed(self, error):
        self.status.setText(f"Server launch failed: {error}")
        self.start_button.setEnabled(True)

    def client(self):
        try:
            start_client(self.directory)
        except OSError as error:
            logger.exception("Client launch failed.")
            self.status.setText(f"Client launch failed: {error}")

    def reject(self):
        if self.worker is None or not self.worker.isRunning():
            super().reject()

    def closeEvent(self, event):
        if self.worker is not None and self.worker.isRunning():
            event.ignore()
        else:
            super().closeEvent(event)
