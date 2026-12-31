# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from weakref import WeakSet

from PyQt6 import QtCore, QtWidgets, sip


class WindowPlacementManager(QtCore.QObject):
    """
    Remembers the placement of every top-level window and restores it the next time the window is shown.
    Installed once as an application-wide event filter so no individual window needs to opt in.  A saved
    placement that no longer fits on any connected screen (e.g. resolution changed, monitor removed) is
    replaced by centering the window on the primary screen. Named splitters with rememberPosition enabled
    also restore their saved divider positions when first shown.

    Once a dashboard is set with center_popups_on, popups (dialog windows and modal windows) open centered on it,
    keeping only their remembered size; other windows keep restoring their own position.
    """

    SETTINGS_GROUP = "WindowPlacement"
    SPLITTER_SETTINGS_GROUP = "SplitterPositions"
    __TRACKED_WINDOW_TYPES = (QtCore.Qt.WindowType.Window, QtCore.Qt.WindowType.Dialog)

    def __init__(self, app: QtWidgets.QApplication, settings: QtCore.QSettings = None):
        super().__init__(app)
        self.__app = app
        self.__settings = settings or QtCore.QSettings("SubSpace", "SubSpace-UI")
        self.__stopped = False
        self.__tracked_splitters = WeakSet()
        self.__dashboard = None
        # Popups shown but not yet painted: Qt may still resize or reposition them (e.g. QMessageBox), so re-center.
        self.__centering = WeakSet()
        app.installEventFilter(self)
        app.aboutToQuit.connect(self.save_all_visible)

    def eventFilter(self, watched, event):
        if (not self.__stopped and isinstance(watched, QtWidgets.QSplitter)
                and watched.property("rememberPosition") and watched.objectName()
                and event.type() == QtCore.QEvent.Type.Show and watched not in self.__tracked_splitters):
            self.__tracked_splitters.add(watched)
            self.restore_splitter(watched)
            watched.splitterMoved.connect(lambda _position, _index: self.save_splitter(watched))
        if not self.__stopped and isinstance(watched, QtWidgets.QWidget) and self.__is_tracked(watched):
            event_type = event.type()
            if event_type == QtCore.QEvent.Type.Show and not event.spontaneous():
                self.restore(watched)
            elif event_type in (QtCore.QEvent.Type.Move, QtCore.QEvent.Type.Resize, QtCore.QEvent.Type.WindowStateChange):
                if watched in self.__centering and event_type != QtCore.QEvent.Type.WindowStateChange:
                    self.__center_on_dashboard(watched)
                if watched.isVisible():
                    self.save(watched)
            elif event_type == QtCore.QEvent.Type.Paint:
                self.__centering.discard(watched)
            elif event_type in (QtCore.QEvent.Type.Hide, QtCore.QEvent.Type.Close):
                self.__centering.discard(watched)
                if not event.spontaneous():
                    self.save(watched)
        return False

    def __splitter_key(self, splitter):
        return "{}/{}/{}".format(
            self.SPLITTER_SETTINGS_GROUP, self.window_key(splitter.window()), splitter.objectName())

    def save_splitter(self, splitter):
        if self.__stopped:
            return
        self.__settings.setValue(self.__splitter_key(splitter), splitter.saveState())
        self.__settings.sync()

    def restore_splitter(self, splitter):
        state = self.__settings.value(self.__splitter_key(splitter))
        if state is None:
            return False
        if not isinstance(state, QtCore.QByteArray) or not splitter.restoreState(state):
            print("Unable to restore splitter position for {}; using the default layout.".format(
                splitter.objectName()))
            return False
        return True

    @staticmethod
    def window_key(window: QtWidgets.QWidget) -> str:
        if window.objectName():
            name = window.objectName()
        elif type(window).__module__.startswith("PyQt6"):
            # Plain Qt windows (QDialog, QMessageBox...) share a class name; the title tells them apart.
            # macOS ignores QMessageBox titles, so fall back to the message text there.
            label = window.windowTitle()
            if not label and isinstance(window, QtWidgets.QMessageBox):
                label = window.text()
            name = "{0}-{1}".format(type(window).__name__, label)
        else:
            name = type(window).__name__
        return name.replace("/", "_").replace("\\", "_")

    def save(self, window: QtWidgets.QWidget) -> None:
        if window.windowState() & QtCore.Qt.WindowState.WindowMinimized:
            return
        maximized = self.__is_really_maximized(window)
        rect = window.normalGeometry() if maximized else window.geometry()
        if not rect.isValid():
            return
        self.__settings.beginGroup(self.SETTINGS_GROUP)
        self.__settings.beginGroup(self.window_key(window))
        self.__settings.setValue("x", rect.x())
        self.__settings.setValue("y", rect.y())
        self.__settings.setValue("width", rect.width())
        self.__settings.setValue("height", rect.height())
        self.__settings.setValue("maximized", maximized)
        self.__settings.endGroup()
        self.__settings.endGroup()

    def center_popups_on(self, dashboard: QtWidgets.QWidget) -> None:
        self.__dashboard = dashboard

    def restore(self, window: QtWidgets.QWidget) -> bool:
        rect, maximized = self.saved_placement(window)
        if self.__is_popup(window) and self.__dashboard_is_showing():
            if rect is not None:
                window.resize(rect.size())
            self.__centering.add(window)
            self.__center_on_dashboard(window)
            return True
        if rect is None:
            return False
        if not self.__fits_on_a_screen(rect):
            rect = self.__centered_on_primary_screen(rect.size())
        window.setGeometry(rect)
        if maximized and self.__is_resizable(window):
            window.setWindowState(window.windowState() | QtCore.Qt.WindowState.WindowMaximized)
        return True

    def saved_placement(self, window: QtWidgets.QWidget):
        self.__settings.beginGroup(self.SETTINGS_GROUP)
        self.__settings.beginGroup(self.window_key(window))
        try:
            values = [self.__settings.value(name) for name in ("x", "y", "width", "height")]
            maximized = str(self.__settings.value("maximized", False)).lower() == "true"
        finally:
            self.__settings.endGroup()
            self.__settings.endGroup()
        try:
            x, y, width, height = (int(value) for value in values)
        except (TypeError, ValueError):
            return None, False
        if width <= 0 or height <= 0:
            return None, False
        return QtCore.QRect(x, y, width, height), maximized

    def save_all_visible(self) -> None:
        for window in self.__app.topLevelWidgets():
            if self.__is_tracked(window) and window.isVisible():
                self.save(window)
        self.__settings.sync()
        # Windows torn down during shutdown must not overwrite placements (or touch already-deleted settings).
        self.__stopped = True
        self.__app.removeEventFilter(self)

    def __is_popup(self, window: QtWidgets.QWidget) -> bool:
        return window is not self.__dashboard and (
            window.windowType() == QtCore.Qt.WindowType.Dialog or window.isModal())

    def __dashboard_is_showing(self) -> bool:
        dashboard = self.__dashboard
        return (dashboard is not None and not sip.isdeleted(dashboard) and dashboard.isVisible()
                and not dashboard.isMinimized())

    def __center_on_dashboard(self, window: QtWidgets.QWidget) -> None:
        if not self.__dashboard_is_showing():
            return
        dashboard = self.__dashboard.geometry()
        available = self.__dashboard.screen().availableGeometry()
        size = window.size().boundedTo(available.size())
        # Keep the whole popup on the dashboard's screen even when the dashboard is partly off it.
        x = min(max(dashboard.center().x() - (size.width() - 1) // 2, available.left()),
                available.right() - size.width() + 1)
        y = min(max(dashboard.center().y() - (size.height() - 1) // 2, available.top()),
                available.bottom() - size.height() + 1)
        target = QtCore.QRect(x, y, size.width(), size.height())
        if window.geometry() != target:
            window.setGeometry(target)

    def __is_tracked(self, widget: QtWidgets.QWidget) -> bool:
        return widget.isWindow() and widget.windowType() in self.__TRACKED_WINDOW_TYPES

    def __is_really_maximized(self, window: QtWidgets.QWidget) -> bool:
        # macOS reports any window that cannot be zoomed further (e.g. fixed-size windows) as maximized, so only
        # trust the flag when the window can grow and actually fills the screen it is on.
        if not window.windowState() & (QtCore.Qt.WindowState.WindowMaximized | QtCore.Qt.WindowState.WindowFullScreen):
            return False
        if not self.__is_resizable(window):
            return False
        screen = window.screen() if hasattr(window, "screen") else self.__app.primaryScreen()
        available = screen.availableGeometry()
        frame = window.frameGeometry()
        return frame.width() >= available.width() - 20 and frame.height() >= available.height() - 20

    @staticmethod
    def __is_resizable(window: QtWidgets.QWidget) -> bool:
        return window.minimumSize() != window.maximumSize()

    def __fits_on_a_screen(self, rect: QtCore.QRect) -> bool:
        return any(screen.availableGeometry().contains(rect) for screen in self.__app.screens())

    def __centered_on_primary_screen(self, size: QtCore.QSize) -> QtCore.QRect:
        available = self.__app.primaryScreen().availableGeometry()
        size = size.boundedTo(available.size())
        center = available.center()
        return QtCore.QRect(
            center.x() - (size.width() - 1) // 2,
            center.y() - (size.height() - 1) // 2,
            size.width(),
            size.height(),
        )
