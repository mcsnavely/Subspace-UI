# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import sqlite3
import sys
from unittest.mock import Mock

from PyQt6 import QtWidgets
import pytest

from installer import wizard as module
from installer.core import install
from installer.server_properties import PROPERTY_DEFAULTS
from installer.wizard import InstallerWizard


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
    assert wizard.button(QtWidgets.QWizard.WizardButton.CancelButton).isVisible()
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


@pytest.mark.parametrize("start_at_login", [True, False])
def test_finished_installation_is_handed_to_the_menu_bar_app(qtbot, payload, options, start_at_login):
    calls = []
    wizard = InstallerWizard(payload, registration=lambda directory, login: calls.append(
        ("register", directory, login)), opener=lambda directory: calls.append(("open", directory)))
    qtbot.addWidget(wizard)
    wizard.show()
    assert wizard.settings.start_at_login.isChecked() == (sys.platform == "darwin")
    wizard.next()
    populate(wizard, options)
    wizard.settings.start_at_login.setChecked(start_at_login)
    wizard.next()
    assert ("start now and at every login" in wizard.review.summary.text()) == start_at_login
    wizard.next()
    qtbot.waitUntil(lambda: wizard.install_page.complete and not wizard.busy, timeout=30000)
    assert calls == [("register", options.directory, start_at_login)]
    assert "SubSpace Server menu-bar app" in wizard.install_page.status.text()
    wizard.accept()
    assert calls[-1] == ("open", options.directory)


@pytest.mark.parametrize("failure", ["start", "setup", "open"])
def test_menu_bar_hand_off_failures_do_not_fail_the_installation(qtbot, payload, options, failure, caplog):
    def register(directory, login):
        if failure == "setup":
            raise OSError("launchctl unavailable")
        return "The server could not be started: port in use" if failure == "start" else None

    def open_manager(directory):
        raise OSError("cannot open")

    wizard = InstallerWizard(payload, registration=register, opener=open_manager)
    qtbot.addWidget(wizard)
    wizard.show()
    wizard.next()
    populate(wizard, options)
    wizard.next()
    wizard.next()
    qtbot.waitUntil(lambda: wizard.install_page.complete and not wizard.busy, timeout=30000)
    status = wizard.install_page.status.text()
    assert (options.directory / "subspace_db.sqlite").is_file()
    if failure == "start":
        assert "could not be started: port in use" in status
    elif failure == "setup":
        assert "could not be set up: launchctl unavailable" in status
    else:
        wizard.accept()
        assert "Unable to open the SubSpace Server menu-bar app" in caplog.text
        assert not wizard.isVisible()


def test_closing_without_installing_does_not_open_the_menu_bar_app(qtbot, payload):
    opened = []
    wizard = InstallerWizard(payload, opener=opened.append)
    qtbot.addWidget(wizard)
    wizard.accept()
    assert opened == []


def test_fresh_install_defaults_enable_encryption(qtbot, payload):
    wizard = InstallerWizard(payload)
    qtbot.addWidget(wizard)
    settings = wizard.settings
    assert settings.server_property_fields["useEncryption"].currentData() == "true"
    assert (settings.user_id.text(), settings.first_name.text(), settings.last_name.text()) == ("1000", "Admin", "User")
    assert settings.previous_installation.text() == ""


def test_existing_installation_settings_become_the_defaults(qtbot, payload, options, tmp_path):
    customized = {**options.server_properties, "useEncryption": "false", "subspace.system.name": "Old System",
                  "server.port": "1999", "logging.level.root": "info"}
    install(payload, module.InstallOptions(options.directory, 77, "Ada", "King Lovelace", "old%secret", 1999,
                                           customized), lambda *args: None)
    wizard = InstallerWizard(payload)
    qtbot.addWidget(wizard)
    settings = wizard.settings
    fields = settings.server_property_fields
    settings.user_id.setText("555")

    settings.directory.setText(str(options.directory))

    assert settings.user_id.text() == "555"
    assert (settings.first_name.text(), settings.last_name.text()) == ("Ada", "King Lovelace")
    assert settings.password.text() == settings.confirm_password.text() == "old%secret"
    assert fields["useEncryption"].currentData() == "false"
    assert fields["server.port"].value() == 1999
    assert fields["logging.level.root"].currentText() == "info"
    assert fields["subspace.system.name"].text() == "Old System"
    assert fields["email.smtp.password"].text() == options.server_properties["email.smtp.password"]
    assert fields["plugins.directory"].text() == str(options.directory / "server-plugins")
    assert "loaded from the existing installation" in settings.previous_installation.text()

    fields["subspace.system.name"].setText("Edited")
    settings.directory.setText(str(tmp_path / "fresh"))

    assert fields["subspace.system.name"].text() == "Edited"
    assert fields["useEncryption"].currentData() == "true"
    assert fields["server.port"].value() == 1776
    assert settings.password.text() == ""
    assert (settings.first_name.text(), settings.last_name.text()) == ("Admin", "User")
    assert fields["plugins.directory"].text() == str(tmp_path / "fresh" / "server-plugins")
    assert settings.previous_installation.text() == ""


def test_unrecognized_folder_keeps_fresh_defaults(qtbot, payload, tmp_path):
    folder = tmp_path / "other"
    folder.mkdir()
    (folder / "notes.txt").write_text("not SubSpace")
    wizard = InstallerWizard(payload)
    qtbot.addWidget(wizard)
    wizard.settings.directory.setText(str(folder))
    assert wizard.settings.first_name.text() == "Admin"
    assert wizard.settings.previous_installation.text() == ""


def test_about_button_shows_the_license_and_attribution(qtbot, payload, monkeypatch):
    wizard = InstallerWizard(payload)
    qtbot.addWidget(wizard)
    about = Mock()
    monkeypatch.setattr(module, "show_about", about)
    button = wizard.button(QtWidgets.QWizard.WizardButton.CustomButton1)
    assert button.text() == "About…"
    button.click()
    assert about.call_args.args[:3] == (wizard, "SubSpace Installer", module.UI_VERSION)
