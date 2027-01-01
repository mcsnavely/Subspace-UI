# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import pytest
from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtTest import QSignalSpy

from view.custom_ui_components.status_ribbon import StatusRibbon

def metric(ribbon, key):
    return ribbon.metric_labels[key][1]


LEFT = QtCore.Qt.MouseButton.LeftButton


@pytest.fixture
def ribbon(qtbot):
    ribbon = StatusRibbon()
    qtbot.addWidget(ribbon)
    return ribbon


def test_ribbon_is_a_frameless_always_on_top_tool_window(ribbon):
    flags = ribbon.windowFlags()
    assert flags & QtCore.Qt.WindowType.FramelessWindowHint
    assert flags & QtCore.Qt.WindowType.WindowStaysOnTopHint
    assert ribbon.state_label.text() == "○ Not connected"


def test_connection_state_is_shown(ribbon):
    ribbon.set_connected(True)
    assert ribbon.state_label.text() == "● Connected"
    ribbon.set_connected(False)
    assert ribbon.state_label.text() == "○ Not connected"


def test_system_statistics_are_shown_and_cleared(ribbon):
    ribbon.show_status({"connectedUsers": 3, "loggedInUsers": 1, "totalMessages": 345,
                        "databaseSizeBytes": 5 * 1024 * 1024})
    ribbon.show()
    assert metric(ribbon, "connectedUsers").text().endswith("3")
    assert metric(ribbon, "loggedInUsers").text().endswith("1")
    assert metric(ribbon, "totalMessages").text().endswith("345")
    assert metric(ribbon, "connectedUsers").isVisible()
    assert not metric(ribbon, "totalFiles").isVisible()
    assert ribbon.database_label.text() == "DB 5.0 MB"
    ribbon.clear_status()
    assert not metric(ribbon, "connectedUsers").isVisible()
    assert not ribbon.database_label.isVisible()


def test_showing_the_ribbon_places_it_on_the_screen_then_remembers_its_position(ribbon):
    ribbon.show_ribbon()
    assert ribbon.isVisible()
    first = ribbon.last_position
    assert first is not None
    ribbon.hide_ribbon()
    assert not ribbon.isVisible()
    ribbon.last_position = QtCore.QPoint(40, 50)
    ribbon.show_ribbon()
    assert ribbon.pos() == QtCore.QPoint(40, 50)


def test_dragging_moves_the_ribbon_without_restoring(qtbot, ribbon):
    ribbon.show_ribbon()
    restore = QSignalSpy(ribbon.restore_requested)
    start = ribbon.pos()
    qtbot.mousePress(ribbon, LEFT, pos=QtCore.QPoint(5, 5))
    event = QtGui.QMouseEvent(
        QtCore.QEvent.Type.MouseMove, QtCore.QPointF(5, 5), QtCore.QPointF(start) + QtCore.QPointF(5 + 60, 5 + 30),
        QtCore.Qt.MouseButton.NoButton, LEFT, QtCore.Qt.KeyboardModifier.NoModifier)
    QtWidgets.QApplication.sendEvent(ribbon, event)
    assert ribbon.pos() == start + QtCore.QPoint(60, 30)
    assert ribbon.last_position == ribbon.pos()
    qtbot.mouseRelease(ribbon, LEFT, pos=QtCore.QPoint(5, 5))
    assert len(restore) == 0


def test_a_click_without_dragging_requests_a_restore(qtbot, ribbon):
    ribbon.show_ribbon()
    restore = QSignalSpy(ribbon.restore_requested)
    qtbot.mouseClick(ribbon, LEFT, pos=QtCore.QPoint(5, 5))
    assert len(restore) == 1


def test_the_restore_button_requests_a_restore(qtbot, ribbon):
    ribbon.show_ribbon()
    restore = QSignalSpy(ribbon.restore_requested)
    qtbot.mouseClick(ribbon.restore_button, LEFT)
    assert len(restore) == 1


def test_moves_without_a_press_and_other_buttons_are_ignored(qtbot, ribbon):
    ribbon.show_ribbon()
    restore = QSignalSpy(ribbon.restore_requested)
    start = ribbon.pos()
    move = QtGui.QMouseEvent(
        QtCore.QEvent.Type.MouseMove, QtCore.QPointF(5, 5), QtCore.QPointF(500, 500),
        QtCore.Qt.MouseButton.NoButton, QtCore.Qt.MouseButton.NoButton, QtCore.Qt.KeyboardModifier.NoModifier)
    QtWidgets.QApplication.sendEvent(ribbon, move)
    qtbot.mouseClick(ribbon, QtCore.Qt.MouseButton.RightButton, pos=QtCore.QPoint(5, 5))
    assert ribbon.pos() == start and len(restore) == 0


def test_small_wobbles_are_not_drags(qtbot, ribbon):
    ribbon.show_ribbon()
    restore = QSignalSpy(ribbon.restore_requested)
    qtbot.mousePress(ribbon, LEFT, pos=QtCore.QPoint(5, 5))
    start = ribbon.pos()
    move = QtGui.QMouseEvent(
        QtCore.QEvent.Type.MouseMove, QtCore.QPointF(5, 5), QtCore.QPointF(start) + QtCore.QPointF(6, 6),
        QtCore.Qt.MouseButton.NoButton, LEFT, QtCore.Qt.KeyboardModifier.NoModifier)
    QtWidgets.QApplication.sendEvent(ribbon, move)
    assert ribbon.pos() == start
    qtbot.mouseRelease(ribbon, LEFT, pos=QtCore.QPoint(5, 5))
    assert len(restore) == 1


def test_the_ribbon_paints(ribbon):
    ribbon.show_ribbon()
    assert not ribbon.grab().isNull()
