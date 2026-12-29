from PyQt6 import QtCore, QtGui, QtWidgets


def open_web_link(url: QtCore.QUrl, parent: QtWidgets.QWidget) -> bool:
    if url.scheme() not in ("https", "http"):
        return False
    if not url.isValid() or not url.host() or not QtGui.QDesktopServices.openUrl(url):
        QtWidgets.QMessageBox.warning(parent, "Could not open link", "The web link could not be opened.")
    return True
