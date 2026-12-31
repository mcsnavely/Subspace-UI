# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import pytest
from PyQt6 import QtCore, QtWidgets

from utils.window_placement import WindowPlacementManager


class PlacedWindow(QtWidgets.QWidget):
    pass


@pytest.fixture
def settings(tmp_path):
    return QtCore.QSettings(str(tmp_path / "placement.ini"), QtCore.QSettings.Format.IniFormat)


@pytest.fixture
def manager(qapp, settings):
    placement_manager = WindowPlacementManager(qapp, settings)
    yield placement_manager
    qapp.removeEventFilter(placement_manager)
    qapp.aboutToQuit.disconnect(placement_manager.save_all_visible)
    placement_manager.setParent(None)


def available_geometry(qapp):
    return qapp.primaryScreen().availableGeometry()


def inside_rect(qapp, width=200, height=150):
    available = available_geometry(qapp)
    # Leave room for native title bars so the window manager doesn't nudge the window.
    return QtCore.QRect(available.x() + 100, available.y() + 100, width, height)


def save_placement(settings, key, rect, maximized=False):
    settings.beginGroup(WindowPlacementManager.SETTINGS_GROUP)
    settings.beginGroup(key)
    settings.setValue("x", rect.x())
    settings.setValue("y", rect.y())
    settings.setValue("width", rect.width())
    settings.setValue("height", rect.height())
    settings.setValue("maximized", maximized)
    settings.endGroup()
    settings.endGroup()


def test_window_without_saved_placement_is_left_alone(qtbot, qapp, manager):
    window = PlacedWindow()
    qtbot.addWidget(window)
    window.setGeometry(inside_rect(qapp))
    before = window.geometry()

    assert manager.restore(window) is False
    assert window.geometry() == before


def test_placement_is_saved_when_hidden_and_restored_when_shown_again(qtbot, qapp, manager):
    window = PlacedWindow()
    qtbot.addWidget(window)
    window.show()
    moved = inside_rect(qapp, 220, 160)
    window.setGeometry(moved)
    window.hide()

    window.setGeometry(inside_rect(qapp, 100, 100).translated(15, 15))
    window.show()

    assert window.geometry() == moved
    assert manager.saved_placement(window) == (moved, False)


def test_saved_placement_is_restored_for_a_new_instance_of_the_same_window(qtbot, qapp, settings, manager):
    expected = inside_rect(qapp, 240, 180)
    save_placement(settings, "PlacedWindow", expected)

    window = PlacedWindow()
    qtbot.addWidget(window)
    window.show()

    assert window.geometry() == expected


def test_off_screen_placement_is_centered_on_primary_screen(qtbot, qapp, settings, manager):
    available = available_geometry(qapp)
    save_placement(settings, "PlacedWindow", QtCore.QRect(available.right() + 5000, 40, 200, 150))

    window = PlacedWindow()
    qtbot.addWidget(window)
    window.show()

    assert window.size() == QtCore.QSize(200, 150)
    assert window.geometry().center() == available.center()


def test_placement_larger_than_screen_is_shrunk_and_centered(qtbot, qapp, settings, manager):
    available = available_geometry(qapp)
    save_placement(settings, "PlacedWindow",
                   QtCore.QRect(available.x(), available.y(), available.width() + 400, available.height() + 300))

    window = PlacedWindow()
    qtbot.addWidget(window)
    window.show()

    assert window.width() <= available.width() and window.height() <= available.height()
    assert available.contains(window.geometry().center())


def test_window_keys_use_object_name_class_name_or_qt_class_and_title(qtbot):
    named = PlacedWindow()
    named.setObjectName("MainWindow")
    unnamed = PlacedWindow()
    message_box = QtWidgets.QMessageBox()
    message_box.setWindowTitle("Message Save Failed")
    untitled_message_box = QtWidgets.QMessageBox()
    untitled_message_box.setText("The message could not be saved.")
    for widget in (named, unnamed, message_box, untitled_message_box):
        qtbot.addWidget(widget)

    assert WindowPlacementManager.window_key(named) == "MainWindow"
    assert WindowPlacementManager.window_key(unnamed) == "PlacedWindow"
    assert WindowPlacementManager.window_key(message_box) in (
        "QMessageBox-Message Save Failed", "QMessageBox-")  # macOS ignores QMessageBox titles
    assert WindowPlacementManager.window_key(untitled_message_box) == "QMessageBox-The message could not be saved."


def test_child_widgets_and_popups_are_not_tracked(qtbot, qapp, settings, manager):
    parent = PlacedWindow()
    qtbot.addWidget(parent)
    child = QtWidgets.QLabel("child", parent)
    menu = QtWidgets.QMenu()
    qtbot.addWidget(menu)
    menu.addAction("item")
    parent.show()
    menu.popup(QtCore.QPoint(10, 10))
    child.move(5, 5)
    menu.hide()
    parent.hide()

    settings.beginGroup(WindowPlacementManager.SETTINGS_GROUP)
    assert set(settings.childGroups()) == {"PlacedWindow"}
    settings.endGroup()


def test_fixed_size_window_reported_as_maximized_is_not_saved_as_maximized(qtbot, qapp, manager):
    # macOS reports fixed-size windows as "zoomed"; that must not be persisted as maximized.
    window = PlacedWindow()
    qtbot.addWidget(window)
    window.setFixedSize(300, 200)
    window.show()
    window.move(inside_rect(qapp).topLeft())
    window.setWindowState(QtCore.Qt.WindowState.WindowMaximized)

    manager.save(window)

    assert manager.saved_placement(window)[1] is False


def test_stale_maximized_flag_is_ignored_for_fixed_size_window(qtbot, qapp, settings, manager):
    expected = inside_rect(qapp, 300, 200)
    save_placement(settings, "PlacedWindow", expected, maximized=True)

    window = PlacedWindow()
    qtbot.addWidget(window)
    window.setFixedSize(300, 200)
    window.show()

    assert window.geometry() == expected


def test_placements_are_not_changed_after_application_quit_starts(qtbot, qapp, manager):
    window = PlacedWindow()
    qtbot.addWidget(window)
    window.show()
    saved = inside_rect(qapp, 220, 160)
    window.setGeometry(saved)

    manager.save_all_visible()
    window.setGeometry(inside_rect(qapp, 120, 120).translated(40, 40))
    window.hide()

    assert manager.saved_placement(window) == (saved, False)


def splitter_window(qtbot, orientation):
    window = PlacedWindow()
    qtbot.addWidget(window)
    window.setObjectName("MainWindow")
    window.resize(600, 400)
    layout = QtWidgets.QVBoxLayout(window)
    splitter = QtWidgets.QSplitter(orientation)
    splitter.setObjectName("dashboard_splitter")
    splitter.setProperty("rememberPosition", True)
    splitter.setChildrenCollapsible(False)
    splitter.addWidget(QtWidgets.QLabel("First panel"))
    splitter.addWidget(QtWidgets.QLabel("Second panel"))
    layout.addWidget(splitter)
    return window, splitter


@pytest.mark.parametrize("orientation", [QtCore.Qt.Orientation.Horizontal, QtCore.Qt.Orientation.Vertical])
def test_splitter_drag_is_persisted_and_restored_for_new_window(qtbot, settings, manager, orientation):
    window, splitter = splitter_window(qtbot, orientation)
    window.show()
    splitter.moveSplitter(140, 1)
    expected = splitter.sizes()
    disk_settings = QtCore.QSettings(settings.fileName(), QtCore.QSettings.Format.IniFormat)
    assert disk_settings.value("SplitterPositions/MainWindow/dashboard_splitter") == splitter.saveState()
    window.close()

    restored_window, restored_splitter = splitter_window(qtbot, orientation)
    restored_window.show()
    assert restored_splitter.sizes() == expected
    assert not restored_splitter.childrenCollapsible()
    restored_window.hide()
    restored_window.show()
    assert restored_splitter.sizes() == expected


def test_unmarked_splitter_does_not_save_positions(qtbot, settings, manager):
    window, splitter = splitter_window(qtbot, QtCore.Qt.Orientation.Horizontal)
    splitter.setProperty("rememberPosition", False)
    window.show()
    splitter.moveSplitter(140, 1)
    assert not settings.contains("SplitterPositions/MainWindow/dashboard_splitter")


@pytest.mark.parametrize("state", ["invalid", QtCore.QByteArray(b"invalid")])
def test_invalid_splitter_state_reports_error_and_keeps_defaults(qtbot, settings, manager, capsys, state):
    settings.setValue("SplitterPositions/MainWindow/dashboard_splitter", state)
    window, splitter = splitter_window(qtbot, QtCore.Qt.Orientation.Horizontal)
    window.show()
    assert "Unable to restore splitter position" in capsys.readouterr().out
    assert all(size > 0 for size in splitter.sizes())


def test_splitter_positions_are_not_overwritten_during_shutdown(qtbot, settings, manager):
    window, splitter = splitter_window(qtbot, QtCore.Qt.Orientation.Horizontal)
    window.show()
    splitter.moveSplitter(140, 1)
    key = "SplitterPositions/MainWindow/dashboard_splitter"
    saved = settings.value(key)
    manager.save_all_visible()
    splitter.moveSplitter(220, 1)
    assert settings.value(key) == saved


@pytest.fixture
def dashboard(qtbot, qapp, manager):
    window = QtWidgets.QMainWindow()
    qtbot.addWidget(window)
    window.setObjectName("dashboard")
    window.setGeometry(inside_rect(qapp, 500, 360))
    window.show()
    qtbot.waitExposed(window)
    manager.center_popups_on(window)
    return window


def assert_centered_on(popup, dashboard):
    assert abs(popup.geometry().center().x() - dashboard.geometry().center().x()) <= 1
    assert abs(popup.geometry().center().y() - dashboard.geometry().center().y()) <= 1


class ModalWindow(QtWidgets.QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowModality(QtCore.Qt.WindowModality.ApplicationModal)


def test_dialogs_open_centered_on_the_dashboard_with_their_remembered_size(qtbot, qapp, settings, dashboard):
    other_window = PlacedWindow()
    qtbot.addWidget(other_window)
    other_window.setGeometry(inside_rect(qapp, 220, 160).translated(400, 200))
    other_window.show()
    dialog = QtWidgets.QDialog(other_window)
    dialog.setObjectName("savedDialog")
    save_placement(settings, "savedDialog", QtCore.QRect(0, 0, 260, 140))

    dialog.show()
    qtbot.waitExposed(dialog)

    assert dialog.size() == QtCore.QSize(260, 140)
    assert_centered_on(dialog, dashboard)


@pytest.mark.parametrize("make_popup", [
    lambda parent: QtWidgets.QMessageBox(
        QtWidgets.QMessageBox.Icon.Critical, "Failed", "A long explanation of what went wrong. " * 6,
        QtWidgets.QMessageBox.StandardButton.Close, parent),
    lambda parent: ModalWindow(),
], ids=["message box sized while showing", "parentless modal window"])
def test_popups_are_centered_after_qt_finishes_sizing_them(qtbot, qapp, dashboard, make_popup):
    other_window = PlacedWindow()
    qtbot.addWidget(other_window)
    other_window.setGeometry(inside_rect(qapp, 220, 160))
    other_window.show()
    popup = make_popup(other_window)
    qtbot.addWidget(popup)

    popup.show()
    qtbot.waitExposed(popup)
    qapp.processEvents()

    assert_centered_on(popup, dashboard)


def test_popup_can_be_moved_after_it_appears(qtbot, qapp, dashboard):
    dialog = QtWidgets.QDialog(dashboard)
    dialog.resize(200, 100)
    dialog.show()
    qtbot.waitExposed(dialog)
    qapp.processEvents()
    moved = dialog.pos() + QtCore.QPoint(30, 20)

    dialog.move(moved)
    dialog.resize(220, 110)

    assert dialog.pos() == moved


def test_popup_near_the_screen_edge_stays_on_the_dashboards_screen(qtbot, qapp, dashboard):
    available = dashboard.screen().availableGeometry()
    dashboard.setGeometry(available.right() - 120, available.bottom() - 80, 300, 200)
    dialog = QtWidgets.QDialog(dashboard)
    dialog.resize(260, 180)

    dialog.show()
    qtbot.waitExposed(dialog)

    assert available.contains(dialog.geometry())


def test_ordinary_windows_keep_their_own_position_when_a_dashboard_is_set(qtbot, qapp, settings, dashboard):
    rect = inside_rect(qapp, 210, 150).translated(150, 120)
    save_placement(settings, "PlacedWindow", rect)
    window = PlacedWindow()
    qtbot.addWidget(window)

    window.show()

    assert window.geometry() == rect


def test_popups_restore_their_own_position_while_the_dashboard_is_hidden(qtbot, qapp, settings, dashboard):
    dashboard.hide()
    rect = inside_rect(qapp, 240, 130).translated(60, 40)
    save_placement(settings, "hiddenDashboardDialog", rect)
    dialog = QtWidgets.QDialog()
    qtbot.addWidget(dialog)
    dialog.setObjectName("hiddenDashboardDialog")

    dialog.show()

    assert dialog.geometry() == rect


def test_popup_stops_following_a_dashboard_that_closes_while_it_opens(qtbot, qapp, dashboard):
    dialog = QtWidgets.QDialog()
    qtbot.addWidget(dialog)
    dialog.resize(200, 100)
    dialog.show()
    dashboard.hide()
    moved = dialog.pos() + QtCore.QPoint(25, 15)

    dialog.move(moved)

    assert dialog.pos() == moved
