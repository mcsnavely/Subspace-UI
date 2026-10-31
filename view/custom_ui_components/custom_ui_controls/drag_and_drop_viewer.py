import base64

from PyQt5 import QtGui, QtCore, QtWidgets
from PyQt5.QtCore import Qt, QByteArray, QBuffer, QIODevice
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import QLabel, QScrollArea, QMessageBox


class DragAndDropViewer(QScrollArea):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.ddi = DragAndDropImage(self)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setWidget(self.ddi)
        self.image_error_dialog = None

    def image_to_base64(self):
        if self.ddi.pixmap is None:
            return ""
        b = QByteArray()
        buf = QBuffer(b)
        if not buf.open(QIODevice.WriteOnly):
            raise ValueError("Unable to open the image buffer")
        try:
            if not self.ddi.pixmap.save(buf, "PNG"):
                raise ValueError("Unable to encode the image as PNG")
        finally:
            buf.close()
        return base64.b64encode(b).decode()

    def base64_to_image(self, base64_string):
        if not base64_string.strip():
            self.ddi.pixmap = None
            self.ddi.clear()
            return
        decoded_string = base64.b64decode(base64_string)
        qimg = QtGui.QImage.fromData(decoded_string)
        self.ddi.set_image(QtGui.QPixmap.fromImage(qimg))

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() or e.mimeData().hasImage():
            e.acceptProposedAction()
        else:
            e.ignore()

    def dropEvent(self, event):
        mime = event.mimeData()
        file_path = None
        if mime.hasUrls() and len(mime.urls()) == 1 and mime.urls()[0].isLocalFile():
            file_path = mime.urls()[0].toLocalFile()
            pixmap = QPixmap(file_path)
        elif mime.hasImage():
            image = mime.imageData()
            pixmap = QPixmap(image) if isinstance(image, QPixmap) else QPixmap.fromImage(QtGui.QImage(image))
        else:
            pixmap = QPixmap()
        if pixmap.isNull():
            event.ignore()
            message = "Drop one readable local image file or an image."
            print("Image drop failed: " + message)
            self.image_error_dialog = QMessageBox(
                QMessageBox.Warning, "Image could not be loaded", message, QMessageBox.Close, self)
            self.image_error_dialog.show()
            return
        self.ddi.file_path = file_path
        self.ddi.set_image(pixmap)
        event.setDropAction(Qt.CopyAction)
        event.accept()


class DragAndDropImage(QLabel):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.file_path = None
        self.pixmap = None
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(1, 1)
        self.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Ignored)

    def set_image(self, pixmap):
        self.pixmap = pixmap
        self._update_preview()

    def _update_preview(self):
        if self.pixmap is not None:
            self.setPixmap(self.pixmap.scaled(
                self.contentsRect().size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_preview()

    def get_file_path(self):
        return self.file_path
