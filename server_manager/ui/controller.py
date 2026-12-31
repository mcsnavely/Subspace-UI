# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from concurrent.futures import ThreadPoolExecutor
import logging
import sys

from PyQt6 import QtCore

from server_manager.runtime import ServerRuntime, ServerTarget
from server_manager.service import LoginItem, ServerState, ServerStatus, service_for


logger = logging.getLogger(__name__)
POLL_MILLISECONDS = 2000
UNEXPECTED_FAILURES = {
    ServerState.STARTING: "SubSpace server could not start",
    ServerState.RUNNING: "SubSpace server stopped unexpectedly",
}


class ServerController(QtCore.QObject):
    """Application logic shared by the menu bar and the window; slow work runs on one background thread."""

    status_changed = QtCore.pyqtSignal(object)
    busy_changed = QtCore.pyqtSignal(bool)
    targets_changed = QtCore.pyqtSignal()
    notification = QtCore.pyqtSignal(str, str, bool)
    _completed = QtCore.pyqtSignal(object, object, object)

    def __init__(self, settings, service_factory=service_for, runtime_factory=ServerRuntime,
                 login_item=None, executor=None, poll_milliseconds=POLL_MILLISECONDS, platform=sys.platform,
                 parent=None):
        super().__init__(parent)
        self.settings = settings
        self.service_factory = service_factory
        self.runtime_factory = runtime_factory
        self.login_item = login_item or LoginItem()
        self.platform = platform
        self.executor = executor or ThreadPoolExecutor(max_workers=1, thread_name_prefix="subspace-manager")
        self.status = None
        self.busy = False
        self._refreshing = False
        self._operation = None
        self._completed.connect(self._deliver, QtCore.Qt.ConnectionType.QueuedConnection)
        self.timer = QtCore.QTimer(self)
        self.timer.setInterval(poll_milliseconds)
        self.timer.timeout.connect(self.refresh)

    @property
    def is_macos(self):
        return self.platform == "darwin"

    @property
    def target(self):
        return self.settings.selected

    def runtime(self):
        target = self.target
        if target is None:
            raise RuntimeError("Add a SubSpace server first.")
        return self.runtime_factory(target)

    def service(self):
        return self.service_factory(self.target)

    def start_polling(self):
        self.timer.start()
        self.refresh()

    def shutdown(self):
        self.timer.stop()
        self.executor.shutdown(wait=False, cancel_futures=True)

    def _submit(self, work, done):
        future = self.executor.submit(work)
        future.add_done_callback(lambda finished: self._completed.emit(
            done, None if finished.exception() else finished.result(), finished.exception()))

    def _deliver(self, done, result, error):
        done(result, error)

    def refresh(self):
        if self._refreshing:
            return
        target = self.target
        if target is None:
            self._apply_status(None)
            return
        self._refreshing = True

        def check():
            return self.service_factory(target).status(self.runtime_factory(target))

        def finished(status, error):
            self._refreshing = False
            if target != self.target:
                return
            if error is not None:
                logger.warning("Unable to read the status of %s: %s", target.name, error)
                status = ServerStatus(ServerState.FAILED, detail=str(error))
            self._apply_status(status)

        self._submit(check, finished)

    def _apply_status(self, status):
        previous = self.status
        if self._operation == "stop" and status is not None and status.active:
            status = ServerStatus(ServerState.STOPPING, status.port, status.pid, "Stopping the server")
        self.status = status
        if (previous is not None and status is not None and not self.busy
                and previous.state in UNEXPECTED_FAILURES and status.state == ServerState.FAILED):
            title = UNEXPECTED_FAILURES[previous.state]
            logger.warning("%s: %s (%s)", self.target.name, title, status.detail)
            self.notification.emit(title, status.detail, True)
        self.status_changed.emit(status)

    def _run(self, name, work, success_message="", on_success=None):
        """Serialize a user operation, report its outcome and refresh the status afterwards."""
        if self.busy:
            self.notification.emit("SubSpace Server is busy", "Wait for the current operation to finish.", True)
            return False
        target = self.target
        if target is None:
            self.notification.emit("No server selected", "Add a SubSpace server first.", True)
            return False
        self.busy = True
        self._operation = name
        self.busy_changed.emit(True)
        logger.info("Starting %s for %s.", name, target.name)
        if self.status is not None:
            self._apply_status(self.status)

        def finished(result, error):
            self.busy = False
            self._operation = None
            self.busy_changed.emit(False)
            if error is not None:
                logger.error("%s failed for %s: %s", name.capitalize(), target.name, error)
                self.notification.emit(f"Unable to {name} the server", str(error), True)
            else:
                logger.info("Finished %s for %s.", name, target.name)
                if success_message:
                    self.notification.emit(success_message, target.name, False)
                if on_success is not None:
                    on_success(result)
            self.refresh()

        self._submit(work, finished)
        return True

    def start(self):
        return self._run("start", lambda: self.service().start())

    def stop(self):
        return self._run("stop", lambda: self.service().stop())

    def restart(self):
        return self._run("restart", lambda: self.service().restart())

    def database_command(self, argument, on_success=None):
        """Run --create-db or --load-db, pausing a running server around the maintenance."""
        service = self.service()
        runtime = self.runtime()

        def work():
            was_running = service.service_pid()
            if was_running:
                service.stop()
            try:
                return runtime.database_command(argument)
            finally:
                if was_running:
                    service.start()

        message = "Database created" if argument == "--create-db" else "Seed data loaded"
        return self._run("update the database for", work, message, on_success)

    def open_client(self):
        try:
            self.runtime().open_client()
        except (OSError, RuntimeError, ValueError) as error:
            logger.error("Unable to open the SubSpace client: %s", error)
            self.notification.emit("Unable to open the SubSpace client", str(error), True)

    @property
    def server_running(self):
        return self.status is not None and self.status.active

    @property
    def keep_awake(self):
        return self.target is not None and self.settings.keep_awake(self.target)

    def set_keep_awake(self, enabled):
        if self.target is not None:
            self.settings.set_keep_awake(self.target, enabled)
            logger.info("Keep the Mac awake for %s: %s.", self.target.name, enabled)

    @property
    def server_starts_at_login(self):
        return self.target is not None and self.service().starts_at_login

    def set_server_starts_at_login(self, enabled):
        try:
            self.service().set_start_at_login(enabled)
        except (OSError, RuntimeError) as error:
            logger.error("Unable to change start at login: %s", error)
            self.notification.emit("Unable to change Start at Login", str(error), True)

    @property
    def opens_at_login(self):
        return self.login_item.enabled

    def set_opens_at_login(self, enabled):
        try:
            self.login_item.set_enabled(enabled)
        except OSError as error:
            logger.error("Unable to change Open at Login: %s", error)
            self.notification.emit("Unable to change Open at Login", str(error), True)

    def add_target(self, kind, path):
        target = ServerTarget(kind, path)
        self.runtime_factory(target)
        self.settings.add(target)
        self._target_switched()
        return target

    def select_target(self, target):
        self.settings.select(target)
        self._target_switched()

    def remove_target(self, target):
        """Stop the server if needed, remove its launchd files and forget it."""
        def work():
            self.service_factory(target).forget()

        def removed(_result):
            self.settings.remove(target)
            self._target_switched()

        return self._run("remove", work, on_success=removed)

    def _target_switched(self):
        self.status = None
        self.targets_changed.emit()
        self.status_changed.emit(None)
        self.refresh()
