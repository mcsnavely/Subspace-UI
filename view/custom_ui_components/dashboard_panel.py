# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtCore, QtGui, QtWidgets

from utils.color_scheme import dashboard_panel_color, on_application_palette_change


class DashboardPanel(QtWidgets.QGroupBox):
    def __init__(self, title, name):
        super().__init__()
        self.setObjectName(name)
        self.setAccessibleName(title)
        self.title_bar = QtWidgets.QLabel(title, self)
        self.title_bar.setObjectName(name + "_title")
        self.title_bar.setAlignment(QtCore.Qt.AlignmentFlag.AlignVCenter | QtCore.Qt.AlignmentFlag.AlignLeft)
        self.__colors = None
        self.__apply_colors()
        on_application_palette_change(self.__apply_colors)
        self.title_bar.setFixedHeight(self.title_bar.sizeHint().height())

    def __apply_colors(self):
        application_palette = QtWidgets.QApplication.palette()
        name = self.objectName()
        background = dashboard_panel_color(application_palette.color(QtGui.QPalette.ColorRole.Window), name)
        foreground = application_palette.color(QtGui.QPalette.ColorRole.WindowText)
        # An OS light/dark switch sends several palette changes; only recolor when the colors really change.
        if self.__colors == (background, foreground):
            return
        self.__colors = (background, foreground)
        palette = self.palette()
        palette.setColor(QtGui.QPalette.ColorRole.Window, background)
        self.setPalette(palette)
        self.setStyleSheet("""
            QGroupBox#%(name)s {
                border: 1px solid palette(mid);
                border-radius: 10px;
            }
            QGroupBox#%(name)s, QGroupBox#%(name)s QGroupBox,
            QGroupBox#%(name)s QWidget[class="QWidget"], QGroupBox#%(name)s QScrollArea,
            QGroupBox#%(name)s QStackedWidget, QGroupBox#%(name)s QTabWidget::pane,
            QGroupBox#%(name)s QWidget[dashboardSurface="true"] {
                background-color: %(background)s;
            }
        """ % {"name": name, "background": background.name()})
        self.title_bar.setStyleSheet("""
            QLabel {
                background-color: %s;
                color: %s;
                font-weight: 600;
                padding: 4px 10px;
                border-top-left-radius: 9px;
                border-top-right-radius: 9px;
            }
        """ % (background.darker(115).name(), foreground.name()))

    def title(self):
        return self.title_bar.text()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.title_bar.setGeometry(1, 1, max(0, self.width() - 2), self.title_bar.height())
