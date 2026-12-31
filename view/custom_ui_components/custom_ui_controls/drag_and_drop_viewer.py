# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64

from PyQt6 import QtGui, QtCore, QtWidgets
from PyQt6.QtCore import Qt, QByteArray, QBuffer, QIODevice
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QLabel, QScrollArea, QMessageBox


def encode_image(image):
    if image.isNull():
        return ""
    data = QByteArray()
    buffer = QBuffer(data)
    if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):
        raise ValueError("Unable to open the image buffer")
    try:
        if not image.save(buffer, "PNG"):
            raise ValueError("Unable to encode the image as PNG")
    finally:
        buffer.close()
    return base64.b64encode(data).decode()


class DragAndDropViewer(QScrollArea):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.ddi = DragAndDropImage(self)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setWidget(self.ddi)
        self.image_error_dialog = None
        self._loaded_base64 = None
        self._loaded_image_key = None

    def image_to_base64(self):
        if self.ddi.pixmap is None:
            return ""
        return encode_image(self.ddi.pixmap.toImage())

    def clear_image(self):
        self.ddi.pixmap = None
        self.ddi.preview_pixmap = None
        self._loaded_base64 = None
        self._loaded_image_key = None
        self.ddi.file_path = None
        self.ddi.clear()

    def base64_to_image(self, base64_string):
        if (base64_string == self._loaded_base64 and self.ddi.pixmap is not None
                and self.ddi.pixmap.cacheKey() == self._loaded_image_key):
            return
        if not base64_string.strip():
            self.clear_image()
            return
        decoded_string = base64.b64decode(base64_string)
        qimg = QtGui.QImage.fromData(decoded_string)
        self.ddi.set_image(QtGui.QPixmap.fromImage(qimg))
        self._loaded_base64 = base64_string
        self._loaded_image_key = self.ddi.pixmap.cacheKey()

    def remember_image_encoding(self, value, image_key):
        if self.ddi.pixmap is not None and self.ddi.pixmap.cacheKey() == image_key:
            self._loaded_base64 = value
            self._loaded_image_key = image_key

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
                QMessageBox.Icon.Warning, "Image could not be loaded", message, QMessageBox.StandardButton.Close, self)
            self.image_error_dialog.show()
            return
        self.ddi.file_path = file_path
        self.ddi.set_image(pixmap)
        event.setDropAction(Qt.DropAction.CopyAction)
        event.accept()


class DragAndDropImage(QLabel):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.file_path = None
        self.pixmap = None
        self.preview_pixmap = None
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(1, 1)
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Ignored)

    def set_image(self, pixmap):
        self.pixmap = pixmap
        self.preview_pixmap = (pixmap.scaled(1600, 1200, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation)
                               if pixmap.width() > 1600 or pixmap.height() > 1200 else pixmap)
        self._update_preview()

    def _update_preview(self):
        if self.pixmap is not None and self.preview_pixmap is not None:
            self.setPixmap(self.preview_pixmap.scaled(
                self.contentsRect().size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_preview()

    def get_file_path(self):
        return self.file_path
