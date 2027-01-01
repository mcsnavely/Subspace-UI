# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import logging

from PyQt6 import QtCore, QtGui

logger = logging.getLogger(__name__)

# The server accepts at most 60,000 base64 characters of PNG or JPEG data.
MAX_ENCODED_AVATAR_CHARS = 60000
AVATAR_EDGES = (128, 96, 64)


class AvatarError(ValueError):
    pass


def encode_avatar_image(image: QtGui.QImage) -> str:
    """Crops to a square, downsizes until the PNG fits the server limit and returns it base64 encoded."""
    if image.isNull():
        raise AvatarError("The selected file is not a readable image.")
    side = min(image.width(), image.height())
    square = image.copy((image.width() - side) // 2, (image.height() - side) // 2, side, side)
    for edge in AVATAR_EDGES:
        scaled = square.scaled(edge, edge, QtCore.Qt.AspectRatioMode.IgnoreAspectRatio,
                               QtCore.Qt.TransformationMode.SmoothTransformation) if side > edge else square
        data = QtCore.QByteArray()
        buffer = QtCore.QBuffer(data)
        buffer.open(QtCore.QIODevice.OpenModeFlag.WriteOnly)
        scaled.save(buffer, "PNG")
        buffer.close()
        encoded = base64.b64encode(bytes(data)).decode("ascii")
        if len(encoded) <= MAX_ENCODED_AVATAR_CHARS:
            return encoded
    raise AvatarError("The image is too detailed to use as an avatar. Choose a simpler image.")


def encode_avatar_file(path: str) -> str:
    logger.info("Preparing avatar image from %s", path)
    return encode_avatar_image(QtGui.QImage(path))


def initials(name: str) -> str:
    parts = [part for part in (name or "").replace("_", " ").split() if part]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][:1].upper()
    return (parts[0][:1] + parts[-1][:1]).upper()


def avatar_pixmap(encoded: str | None, name: str, size: int,
                  fallback_color: QtGui.QColor | None = None) -> QtGui.QPixmap:
    """A circular avatar; falls back to the user's initials when there is no usable image."""
    device_ratio = 2
    pixmap = QtGui.QPixmap(size * device_ratio, size * device_ratio)
    pixmap.setDevicePixelRatio(device_ratio)
    pixmap.fill(QtCore.Qt.GlobalColor.transparent)
    source = QtGui.QImage()
    if encoded:
        try:
            source.loadFromData(base64.b64decode(encoded, validate=True))
        except (ValueError, TypeError):
            source = QtGui.QImage()
    painter = QtGui.QPainter(pixmap)
    painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform)
    circle = QtGui.QPainterPath()
    circle.addEllipse(0, 0, size, size)
    painter.setClipPath(circle)
    if not source.isNull():
        painter.drawImage(QtCore.QRectF(0, 0, size, size), source)
    else:
        painter.fillRect(QtCore.QRectF(0, 0, size, size), fallback_color or QtGui.QColor("#5e6ad2"))
        font = painter.font()
        font.setPixelSize(max(8, int(size * 0.4)))
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QtGui.QColor("white"))
        painter.drawText(QtCore.QRectF(0, 0, size, size), QtCore.Qt.AlignmentFlag.AlignCenter, initials(name))
    painter.end()
    return pixmap
