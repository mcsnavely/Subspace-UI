# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import logging
import sys

from PyQt6 import QtGui, QtWidgets
import pytest

from utils.about_dialog import ABOUT_ACTION_NAME, ABOUT_DIALOG_NAME, add_about_menu, show_about
from utils.legal_notice import (ADDITIONAL_TERMS, ATTRIBUTION, COPYRIGHT, LICENSE_URL, STARTUP_LICENSE, about_html,
                                about_lines, about_title, log_startup_notice, startup_notice_lines)


def open_about_dialog():
    return next(widget for widget in QtWidgets.QApplication.topLevelWidgets()
                if widget.objectName() == ABOUT_DIALOG_NAME and widget.isVisible())


def test_about_lines_include_version_description_attribution_and_terms():
    lines = about_lines("Tool", "1.2", "Does things.")
    assert lines[:2] == ["Tool 1.2", "Does things."]
    for expected in (COPYRIGHT, ATTRIBUTION, *ADDITIONAL_TERMS):
        assert expected in lines
    assert about_lines("Tool")[:2] == ["Tool", ""]


def test_startup_notice_names_the_app_copyright_attribution_and_license():
    assert startup_notice_lines("Tool", "1.2") == ["Tool 1.2", COPYRIGHT, ATTRIBUTION, STARTUP_LICENSE]
    assert startup_notice_lines("Tool")[0] == "Tool"
    assert "GPL-3.0-only" in STARTUP_LICENSE and LICENSE_URL in STARTUP_LICENSE


def test_log_startup_notice_logs_each_line_at_info(caplog):
    caplog.set_level(logging.INFO)
    log_startup_notice(logging.getLogger("notice-test"), "Tool", "1.2")
    assert [(record.levelno, record.getMessage()) for record in caplog.records] == [
        (logging.INFO, line) for line in startup_notice_lines("Tool", "1.2")]


def test_about_html_escapes_text_and_links_the_license():
    html = about_html("A<B>", "1&2", "x < y")
    assert "<h3>A&lt;B&gt; 1&amp;2</h3>" in html and "<p>x &lt; y</p>" in html
    assert f'<a href="{LICENSE_URL}">' in html
    assert "Original author: Michael C Snavely, Sr." in html
    assert "<h3>Tool</h3><p>Copyright" in about_html("Tool")
    assert about_title("Tool") == "About Tool"


def test_show_about_opens_a_non_blocking_dialog_with_the_attribution(qtbot, monkeypatch):
    parent = QtWidgets.QWidget()
    qtbot.addWidget(parent)
    pixmap = QtGui.QPixmap(8, 8)
    pixmap.fill()
    monkeypatch.setattr(QtWidgets.QApplication, "windowIcon", lambda: QtGui.QIcon(pixmap))
    dialog = show_about(parent, "Tool", "1.0", "Does things.")
    assert dialog.isVisible() and dialog.objectName() == ABOUT_DIALOG_NAME
    # Qt omits message box titles on macOS, following its interface guidelines.
    assert dialog.windowTitle() == ("" if sys.platform == "darwin" else "About Tool")
    assert ATTRIBUTION in dialog.text() and "Tool 1.0" in dialog.text()
    assert not dialog.iconPixmap().isNull()
    dialog.accept()
    assert not dialog.isVisible()


def test_main_window_help_menu_opens_about(qtbot):
    window = QtWidgets.QMainWindow()
    qtbot.addWidget(window)
    action = add_about_menu(window, "Tool", "2.0")
    assert action.objectName() == ABOUT_ACTION_NAME and action.text() == "About Tool"
    assert action.menuRole() == QtGui.QAction.MenuRole.AboutRole
    assert window.menuBar().findChild(QtWidgets.QMenu, "help_menu").title() == "&Help"
    action.trigger()
    dialog = open_about_dialog()
    assert dialog.parent() is window and "Tool 2.0" in dialog.text()
    dialog.accept()


def test_plain_widget_gets_a_menu_bar_in_its_layout(qtbot):
    widget = QtWidgets.QWidget()
    qtbot.addWidget(widget)
    QtWidgets.QVBoxLayout(widget)
    action = add_about_menu(widget, "Tool")
    assert isinstance(widget.layout().menuBar(), QtWidgets.QMenuBar)
    assert widget.findChild(QtGui.QAction, ABOUT_ACTION_NAME) is action


def test_widget_without_layout_is_rejected(qtbot):
    widget = QtWidgets.QWidget()
    qtbot.addWidget(widget)
    with pytest.raises(ValueError, match="needs a layout"):
        add_about_menu(widget, "Tool")
