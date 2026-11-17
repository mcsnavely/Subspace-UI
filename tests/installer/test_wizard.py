import json
import socket

from PyQt5 import QtWidgets
import pytest

from installer import wizard as module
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


def test_wizard_review_install_progress_and_completion(qtbot, payload, options):
    wizard = InstallerWizard(payload)
    qtbot.addWidget(wizard)
    wizard.show()
    assert "SubSpace" in wizard.currentPage().title()
    assert not options.directory.exists()
    wizard.next()
    populate(wizard, options)
    wizard.next()
    assert wizard.currentPage() is wizard.review
    assert str(options.directory) in wizard.review.summary.text()
    assert str(options.user_id) in wizard.review.summary.text()
    assert options.password not in wizard.review.summary.text()
    assert "super administrator" in wizard.review.summary.text()
    assert not options.directory.exists()
    wizard.next()
    assert wizard.busy
    assert not wizard.button(QtWidgets.QWizard.CancelButton).isEnabled()
    wizard.close()
    assert wizard.isVisible()
    qtbot.waitUntil(lambda: wizard.install_page.complete and not wizard.busy)
    assert wizard.install_page.bar.value() == 100
    assert (options.directory / "subspace_db.sqlite").is_file()
    assert wizard.button(QtWidgets.QWizard.FinishButton).isEnabled()
    assert wizard.install_page.launch_button.isVisible()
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
    assert not wizard.button(QtWidgets.QWizard.FinishButton).isEnabled()
    assert wizard.button(QtWidgets.QWizard.CancelButton).isEnabled()
    assert not options.directory.exists()


def test_explicit_launch_starts_server_then_client(qtbot, payload, options, monkeypatch):
    calls = []

    def server(directory, progress):
        calls.append("server")
        return type("Process", (), {"pid": 1234})()

    monkeypatch.setattr(module, "start_server", server)
    monkeypatch.setattr(module, "start_client", lambda directory: calls.append("client"))
    wizard = InstallerWizard(payload)
    qtbot.addWidget(wizard)
    wizard.show()
    wizard.next()
    populate(wizard, options)
    wizard.next()
    wizard.next()
    qtbot.waitUntil(lambda: wizard.install_page.complete and not wizard.busy)
    assert calls == []
    wizard.install_page.launch(True)
    qtbot.waitUntil(lambda: not wizard.busy)
    assert calls == ["server", "client"]
    assert "1234" in wizard.install_page.status.text()


@pytest.mark.parametrize("client_failure", [True, False])
def test_launch_failures_remain_visible_without_losing_installation(qtbot, payload, options,
                                                                   monkeypatch, client_failure):
    def server(directory, progress):
        if not client_failure:
            raise RuntimeError("server unavailable")
        return type("Process", (), {"pid": 1234})()

    def client(directory):
        raise OSError("client unavailable")

    monkeypatch.setattr(module, "start_server", server)
    monkeypatch.setattr(module, "start_client", client)
    wizard = InstallerWizard(payload)
    qtbot.addWidget(wizard)
    wizard.show()
    wizard.next()
    populate(wizard, options)
    wizard.next()
    wizard.next()
    qtbot.waitUntil(lambda: wizard.install_page.complete and not wizard.busy)
    wizard.install_page.launch(True)
    qtbot.waitUntil(lambda: not wizard.busy)
    assert "unavailable" in wizard.install_page.status.text()
    assert (options.directory / "subspace_db.sqlite").is_file()
    if not client_failure:
        assert wizard.install_page.launch_button.isEnabled()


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
