# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from unittest.mock import Mock

import pytest
from PyQt6 import QtCore, QtWidgets

from controller.services.session.session_factory import SessionFactory
from view.custom_ui_components.admin.admin_main_ui import UiAdminWindow
from view.custom_ui_components.remote_client.views.messaging_view import MessagingView
from view.custom_ui_components.remote_client.views.welcome_view import WelcomeView
from view.custom_ui_components.custom_ui_controls.compact_layout import CompactTabWidget, compact_layout
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout


def assert_controls_contained(page):
    for widget in page.findChildren(QtWidgets.QWidget):
        if not widget.isVisible() or widget.isWindow():
            continue
        if isinstance(widget, (QtWidgets.QLabel, QtWidgets.QAbstractButton,
                               QtWidgets.QAbstractScrollArea, QtWidgets.QLineEdit,
                               QtWidgets.QComboBox)):
            rect = QtCore.QRect(widget.mapTo(page, QtCore.QPoint()), widget.size())
            assert page.rect().contains(rect), (widget.objectName(), rect, page.rect())
            assert widget.parentWidget().rect().contains(widget.geometry()), (
                widget.objectName(), widget.geometry(), widget.parentWidget().rect())


@pytest.fixture
def admin_window(qtbot):
    controller = Mock(plugin_runtime=None)
    controller.properties_model.contents = []
    controller.plugins_model.contents = {}
    controller.users_model.contents = []
    controller.roles_model.contents = {}
    window = UiAdminWindow(controller, Mock())
    qtbot.addWidget(window)
    window.show()
    return window


@pytest.mark.parametrize("index", range(7))
@pytest.mark.parametrize("width", [360, 520, 900])
def test_admin_pages_shrink_without_page_scroll_or_clipping(qtbot, admin_window, index, width):
    tabs = admin_window.tab_widget
    tabs.setCurrentIndex(index)
    admin_window.resize(width, 900)
    qtbot.wait(20)
    page = tabs.currentWidget()
    assert all(scroll.horizontalScrollBarPolicy() == QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff
               and scroll.verticalScrollBarPolicy() == QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff
               for scroll in page.findChildren(QtWidgets.QScrollArea))
    admin_window.resize(width, 1)
    qtbot.wait(30)
    assert_controls_contained(page)
    assert admin_window.height() < 900
    for editor in page.findChildren((QtWidgets.QTextEdit, QtWidgets.QPlainTextEdit)):
        assert editor.minimumHeight() < 40
    for table in page.findChildren(QtWidgets.QTableView):
        assert table.minimumHeight() < 100


@pytest.mark.parametrize("view_type", [WelcomeView, MessagingView])
def test_client_pages_allow_compact_content_viewports(qtbot, monkeypatch, view_type):
    session = Mock()
    session.user_id = "1"
    session.users_model.contents = []
    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _: session)
    view = view_type("compact", Mock(), Mock())
    qtbot.addWidget(view)
    view.resize(360, 600)
    view.show()
    qtbot.wait(20)
    view.resize(360, 1)
    qtbot.wait(30)
    assert_controls_contained(view)
    assert view.height() < 500
    assert view.findChildren(QtWidgets.QScrollArea) == []


def test_hidden_tabs_do_not_constrain_active_page_width_or_height(qtbot):
    tabs = CompactTabWidget()
    qtbot.addWidget(tabs)
    small = QtWidgets.QWidget()
    large = QtWidgets.QWidget()
    small.setMinimumSize(100, 80)
    large.setMinimumSize(800, 700)
    tabs.addTab(small, "Small")
    tabs.addTab(large, "Large")
    tabs.show()
    tabs.setCurrentWidget(large)
    qtbot.wait(20)
    assert tabs.minimumSizeHint().width() >= 800
    tabs.setCurrentWidget(small)
    tabs.resize(200, 150)
    qtbot.wait(20)
    assert tabs.width() == 200
    assert tabs.height() == 150


def test_wrapped_labels_and_actions_release_space_when_widened(qtbot):
    page = QtWidgets.QWidget()
    qtbot.addWidget(page)
    layout = QtWidgets.QVBoxLayout(page)
    label = QtWidgets.QLabel("A descriptive label that must remain visible while the page becomes narrow.", page)
    label.setWordWrap(True)
    layout.addWidget(label)
    actions = ButtonFlowLayout()
    actions.setContentsMargins(3, 2, 3, 2)
    for name in ("First action", "Second action", "Third action"):
        actions.addWidget(QtWidgets.QPushButton(name, page))
    layout.addLayout(actions)
    compact_layout(page)
    page.resize(200, 300)
    page.show()
    qtbot.wait(20)
    narrow = page.minimumHeight()
    page.resize(700, 300)
    qtbot.wait(20)
    assert page.minimumHeight() < narrow
    page.resize(700, 1)
    qtbot.wait(20)
    assert_controls_contained(page)
    page.resize(200, 1)
    qtbot.wait(20)
    assert page.minimumHeight() == narrow
    assert_controls_contained(page)


def test_containment_controller_is_reused_and_preserves_minimum_floor(qtbot):
    from view.custom_ui_components.custom_ui_controls.compact_layout import contain_layout

    page = QtWidgets.QWidget()
    qtbot.addWidget(page)
    layout = QtWidgets.QVBoxLayout(page)
    layout.addWidget(QtWidgets.QLineEdit(page))
    contain_layout(page, QtCore.QSize(300, 100))
    controller = page._compact_layout
    contain_layout(page)
    assert page._compact_layout is controller
    assert page.minimumSize() == QtCore.QSize(300, 100)
