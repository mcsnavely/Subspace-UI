import json
import socket
import sqlite3

from PyQt6 import QtWidgets
import pytest

from installer import wizard as module
from installer.core import install
from installer.server_properties import PROPERTY_DEFAULTS
from installer.wizard import InstallerWizard


def unused_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def launcher_installation(directory):
    # A real server on the default port would make the launcher report an unmanaged server.
    port = unused_port()
    directory.mkdir(exist_ok=True)
    (directory / "installation.json").write_text(json.dumps({
        "java": "/usr/bin/java",
        "port": port,
        "spring": {"server.port": port, "spring.datasource.url": f"jdbc:sqlite:{directory / 'db.sqlite'}"},
    }))


def populate(wizard, options):
    wizard.settings.directory.setText(str(options.directory))
    wizard.settings.user_id.setText(str(options.user_id))
    wizard.settings.first_name.setText(options.first_name)
    wizard.settings.last_name.setText(options.last_name)
    wizard.settings.password.setText(options.password)
    wizard.settings.confirm_password.setText(options.password)
    for key, value in options.server_properties.items():
        wizard.settings.server_property_fields[key].setText(value)


def test_wizard_review_install_progress_and_completion(qtbot, payload, options):
    wizard = InstallerWizard(payload)
    qtbot.addWidget(wizard)
    wizard.show()
    assert "SubSpace" in wizard.currentPage().title()
    assert not options.directory.exists()
    assert wizard.settings.server_property_fields["spring.application.name"].isReadOnly()
    assert wizard.settings.server_property_fields["logging.level.root"].currentText() == "warn"
    assert wizard.settings.server_property_fields["useEncryption"].currentData() == "true"
    wizard.next()
    populate(wizard, options)
    wizard.settings.server_property_fields["subspace.system.name"].setText("Installed Test System")
    wizard.next()
    assert wizard.currentPage() is wizard.review
    assert str(options.directory) in wizard.review.summary.text()
    assert str(options.user_id) in wizard.review.summary.text()
    assert "Installed Test System" in wizard.review.summary.text()
    assert "Email SMTP host: smtp.example.invalid" in wizard.review.summary.text()
    assert "Email SMTP password: (hidden)" in wizard.review.summary.text()
    assert all(key not in wizard.review.summary.text() for key in ("spring.datasource.", "spring.jpa."))
    assert "installer-test-password" not in wizard.review.summary.text()
    assert options.password not in wizard.review.summary.text()
    assert "super administrator" in wizard.review.summary.text()
    assert not options.directory.exists()
    wizard.next()
    assert wizard.busy
    assert not wizard.button(QtWidgets.QWizard.WizardButton.CancelButton).isEnabled()
    wizard.close()
    assert wizard.isVisible()
    qtbot.waitUntil(lambda: wizard.install_page.complete and not wizard.busy)
    assert wizard.install_page.bar.value() == 100
    assert (options.directory / "subspace_db.sqlite").is_file()
    server_properties = dict(
        line.split("=", 1) for line in (options.directory / "server.properties").read_text().splitlines())
    assert set(server_properties) == set(PROPERTY_DEFAULTS)
    assert server_properties["subspace.system.name"] == "Installed Test System"
    assert wizard.button(QtWidgets.QWizard.WizardButton.FinishButton).isEnabled()
    assert wizard.button(QtWidgets.QWizard.WizardButton.FinishButton).isVisible()
    for button in (QtWidgets.QWizard.WizardButton.BackButton, QtWidgets.QWizard.WizardButton.NextButton,
                   QtWidgets.QWizard.WizardButton.CancelButton, QtWidgets.QWizard.WizardButton.CommitButton):
        assert not wizard.button(button).isVisible()
    assert not wizard.install_page.findChildren(QtWidgets.QAbstractButton)
    assert not wizard.settings.password.text()
    assert not wizard.settings.confirm_password.text()
    wizard.close()


@pytest.mark.parametrize("invalid", ["mismatch", "empty", "non_numeric", "existing"])
def test_settings_validation_shows_errors_without_installing(qtbot, payload, options, invalid):
    wizard = InstallerWizard(payload)
    qtbot.addWidget(wizard)
    wizard.show()
    wizard.next()
    populate(wizard, options)
    if invalid == "mismatch":
        wizard.settings.confirm_password.setText("different")
    elif invalid == "empty":
        wizard.settings.directory.clear()
    elif invalid == "non_numeric":
        wizard.settings.user_id.clear()
    else:
        options.directory.mkdir()
        (options.directory / "keep").write_text("keep")
    wizard.next()
    assert wizard.currentPage() is wizard.settings
    assert wizard.settings.error.text()
    assert not (options.directory / "subspace_db.sqlite").exists()


def test_cancel_before_review_has_no_effect(qtbot, payload, options):
    wizard = InstallerWizard(payload)
    qtbot.addWidget(wizard)
    wizard.show()
    wizard.next()
    populate(wizard, options)
    wizard.reject()
    assert not options.directory.exists()


def test_wizard_upgrades_an_existing_installation(qtbot, payload, options):
    install(payload, options, lambda *args: None)
    wizard = InstallerWizard(payload)
    qtbot.addWidget(wizard)
    wizard.show()
    wizard.next()
    populate(wizard, options)
    wizard.next()
    assert wizard.currentPage() is wizard.review
    assert "existing users preserved" in wizard.review.summary.text()
    assert "backup" in wizard.review.summary.text()
    wizard.next()
    qtbot.waitUntil(lambda: wizard.install_page.complete and not wizard.busy, timeout=30000)
    assert "existing database was upgraded" in wizard.install_page.status.text()
    assert list(options.directory.parent.glob(options.directory.name + "-backup-*"))


def test_wizard_explains_incompatible_upgrade_and_keeps_old_database(qtbot, payload, options):
    install(payload, options, lambda *args: None)
    database = options.directory / "subspace_db.sqlite"
    with sqlite3.connect(database) as connection:
        connection.execute("ALTER TABLE Member ADD COLUMN legacy_data TEXT")
    original = database.read_bytes()
    wizard = InstallerWizard(payload)
    qtbot.addWidget(wizard)
    wizard.show()
    wizard.next()
    populate(wizard, options)
    wizard.next()
    wizard.next()
    qtbot.waitUntil(lambda: not wizard.busy, timeout=30000)
    assert not wizard.install_page.complete
    assert "cannot be used" in wizard.install_page.status.text()
    assert "old database contents" in wizard.install_page.status.text()
    assert database.read_bytes() == original


def test_email_settings_are_required_and_password_is_masked(qtbot, payload, options):
    wizard = InstallerWizard(payload)
    qtbot.addWidget(wizard)
    wizard.show()
    wizard.next()
    populate(wizard, options)
    wizard.settings.server_property_fields["email.smtp.username"].clear()
    assert wizard.settings.server_property_fields["email.smtp.password"].echoMode() == QtWidgets.QLineEdit.EchoMode.Password
    wizard.next()
    assert wizard.currentPage() is wizard.settings
    assert "email.smtp.username" in wizard.settings.error.text()
    assert not options.directory.exists()


def test_bean_definition_overriding_cannot_be_disabled_in_wizard(qtbot, payload):
    wizard = InstallerWizard(payload)
    qtbot.addWidget(wizard)
    editor = wizard.settings.server_property_fields["spring.main.allow-bean-definition-overriding"]
    assert not editor.isEnabled()
    assert editor.currentData() == "true"


def test_install_failure_is_visible_and_wizard_can_close(qtbot, payload, options, monkeypatch):
    def fail(*args):
        raise OSError("not enough space")

    monkeypatch.setattr(module, "install", fail)
    wizard = InstallerWizard(payload)
    qtbot.addWidget(wizard)
    wizard.show()
    wizard.next()
    populate(wizard, options)
    wizard.next()
    wizard.next()
    qtbot.waitUntil(lambda: not wizard.busy)
    assert "not enough space" in wizard.install_page.status.text()
    assert not wizard.button(QtWidgets.QWizard.WizardButton.FinishButton).isEnabled()
    assert wizard.button(QtWidgets.QWizard.WizardButton.CancelButton).isEnabled()
    assert not options.directory.exists()


def test_folder_chooser_preserves_entry_on_cancel(qtbot, payload, monkeypatch):
    wizard = InstallerWizard(payload)
    qtbot.addWidget(wizard)
    monkeypatch.setattr(QtWidgets.QFileDialog, "getExistingDirectory", lambda *args: "/chosen")
    wizard.settings.browse()
    assert wizard.settings.directory.text() == "/chosen"
    monkeypatch.setattr(QtWidgets.QFileDialog, "getExistingDirectory", lambda *args: "")
    wizard.settings.browse()
    assert wizard.settings.directory.text() == "/chosen"


@pytest.mark.parametrize("failure", [True, False])
def test_server_launcher_handles_start_and_client_failures(qtbot, tmp_path, monkeypatch, failure):
    launcher_installation(tmp_path)

    def server(directory, progress):
        progress(0, "Starting")
        if failure:
            raise RuntimeError("server failed")
        return type("Process", (), {"pid": 4567})()

    def client(directory):
        raise OSError("client failed")

    monkeypatch.setattr(module, "start_server", server)
    monkeypatch.setattr(module, "start_client", client)
    launcher = module.ServerLauncher(tmp_path)
    qtbot.addWidget(launcher)
    launcher.show()
    launcher.start()
    qtbot.waitUntil(lambda: launcher.worker is None or not launcher.worker.isRunning())
    qtbot.waitUntil(lambda: ("failed" if failure else "4567") in launcher.status.text())
    assert launcher.start_button.isEnabled() == failure
    launcher.client()
    assert "client failed" in launcher.status.text()
    launcher.close()


def test_server_launcher_cannot_close_during_startup(qtbot, tmp_path, monkeypatch):
    import threading

    launcher_installation(tmp_path)
    release = threading.Event()

    def server(directory, progress):
        release.wait(5)
        return type("Process", (), {"pid": 4567})()

    monkeypatch.setattr(module, "start_server", server)
    launcher = module.ServerLauncher(tmp_path)
    qtbot.addWidget(launcher)
    launcher.show()
    launcher.start()
    try:
        launcher.close()
        launcher.reject()
        assert launcher.isVisible()
    finally:
        release.set()
        launcher.worker.wait()
    launcher.close()
