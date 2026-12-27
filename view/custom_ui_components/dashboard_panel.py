from PyQt6 import QtCore, QtGui, QtWidgets


class DashboardPanel(QtWidgets.QGroupBox):
    def __init__(self, title, name, background, foreground):
        super().__init__()
        self.setObjectName(name)
        self.setAccessibleName(title)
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

        self.title_bar = QtWidgets.QLabel(title, self)
        self.title_bar.setObjectName(name + "_title")
        self.title_bar.setAlignment(QtCore.Qt.AlignmentFlag.AlignVCenter | QtCore.Qt.AlignmentFlag.AlignLeft)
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
        self.title_bar.setFixedHeight(self.title_bar.sizeHint().height())

    def title(self):
        return self.title_bar.text()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.title_bar.setGeometry(1, 1, max(0, self.width() - 2), self.title_bar.height())
