import pytest
from PyQt5 import QtCore, QtWidgets

from utils.window_placement import WindowPlacementManager


class PlacedWindow(QtWidgets.QWidget):
    pass


@pytest.fixture
def settings(tmp_path):
    return QtCore.QSettings(str(tmp_path / "placement.ini"), QtCore.QSettings.IniFormat)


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
    window.setWindowState(QtCore.Qt.WindowMaximized)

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
