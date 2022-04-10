import base64
from io import BytesIO

import buffer as buffer
from PyQt5 import QtGui, QtCore
from PyQt5.QtCore import Qt, QByteArray, QBuffer, QIODevice
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import QLabel, QScrollArea


class DragAndDropViewer(QScrollArea):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.ddi = DragAndDropImage(self)
        self.setWidget(self.ddi)

    def image_to_base64(self):
        if self.ddi.pixmap is None:
            return ""
        b = QByteArray()
        buf = QBuffer(b)
        buf.open(QIODevice.WriteOnly)
        self.ddi.pixmap.save(buf, "PNG")
        return base64.b64encode(b).decode()

    def base64_to_image(self, base64_string):
        if len(base64_string) == 0:
            return
        decoded_string = base64.b64decode(base64_string)
        qimg = QtGui.QImage.fromData(decoded_string)
        self.ddi.set_image(QtGui.QPixmap.fromImage(qimg))

    def setGeometry(self, a0: QtCore.QRect) -> None:
        QScrollArea.setGeometry(self, a0)
        self.ddi.setGeometry(a0)

    def dragEnterEvent(self, e):
        print(e)
        if e.mimeData().hasText():
            e.accept()
        else:
            e.ignore()

    def dropEvent(self, event):
        if event.mimeData().hasImage:
            event.setDropAction(Qt.CopyAction)
            self.ddi.file_path = event.mimeData().urls()[0].toLocalFile()
            self.ddi.set_image(QPixmap(self.ddi.file_path))
            event.accept()
        else:
            event.ignore()


class DragAndDropImage(QLabel):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.file_path = None
        self.pixmap = None

    def set_image(self, pixmap):
        self.pixmap = pixmap
        self.setPixmap(pixmap)
        self.resize(pixmap.width(), pixmap.height())

    def get_file_path(self):
        return self.file_path
