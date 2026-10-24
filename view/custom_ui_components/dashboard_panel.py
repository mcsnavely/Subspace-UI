from PyQt5 import QtCore, QtWidgets


class DashboardPanel(QtWidgets.QGroupBox):
    def __init__(self, title, name, background, foreground):
        super().__init__()
        self.setObjectName(name)
        self.setAccessibleName(title)
        self.title_bar = QtWidgets.QLabel(title, self)
        self.title_bar.setObjectName(name + "_title")
        self.title_bar.setAlignment(QtCore.Qt.AlignVCenter | QtCore.Qt.AlignLeft)
        self.title_bar.setStyleSheet("""
            QLabel {
                background-color: %s;
                color: %s;
                font-weight: 600;
                padding: 4px 10px;
                border: none;
            }
        """ % (background.name(), foreground.name()))
        self.title_bar.setFixedHeight(self.title_bar.sizeHint().height())

    def title(self):
        return self.title_bar.text()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.title_bar.setGeometry(1, 1, max(0, self.width() - 2), self.title_bar.height())
