# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64

import pytest
from PyQt6 import QtCore, QtGui, QtWidgets

from view.custom_ui_components.custom_ui_controls.drag_and_drop_viewer import DragAndDropViewer


def drop(viewer, mime):
    event = QtGui.QDropEvent(
        QtCore.QPointF(5, 5), QtCore.Qt.DropAction.CopyAction, mime, QtCore.Qt.MouseButton.LeftButton, QtCore.Qt.KeyboardModifier.NoModifier)
    viewer.dropEvent(event)
    return event


def test_local_image_drop_roundtrips_without_changing_pixels(qtbot, tmp_path):
    viewer = DragAndDropViewer(None)
    qtbot.addWidget(viewer)
    image = QtGui.QImage(128, 64, QtGui.QImage.Format.Format_ARGB32)
    image.fill(QtGui.QColor("red"))
    path = tmp_path / "banner.png"
    assert image.save(str(path))
    mime = QtCore.QMimeData()
    mime.setUrls([QtCore.QUrl.fromLocalFile(str(path))])
    assert drop(viewer, mime).isAccepted()
    restored = QtGui.QImage.fromData(base64.b64decode(viewer.image_to_base64()))
    assert restored.convertToFormat(QtGui.QImage.Format.Format_ARGB32) == image


@pytest.mark.parametrize("use_pixmap", [False, True])
def test_raw_image_drop_without_urls(qtbot, use_pixmap):
    viewer = DragAndDropViewer(None)
    qtbot.addWidget(viewer)
    image = QtGui.QImage(32, 32, QtGui.QImage.Format.Format_RGB32)
    image.fill(QtGui.QColor("blue"))
    mime = QtCore.QMimeData()
    mime.setImageData(QtGui.QPixmap.fromImage(image) if use_pixmap else image)
    assert drop(viewer, mime).isAccepted()
    assert viewer.ddi.pixmap.toImage() == image


def test_invalid_drop_keeps_previous_image_and_shows_error(qtbot, tmp_path):
    viewer = DragAndDropViewer(None)
    qtbot.addWidget(viewer)
    pixmap = QtGui.QPixmap(32, 32)
    pixmap.fill(QtGui.QColor("green"))
    viewer.ddi.set_image(pixmap)
    before = viewer.image_to_base64()
    mime = QtCore.QMimeData()
    mime.setUrls([QtCore.QUrl.fromLocalFile(str(tmp_path / "missing.png"))])
    assert not drop(viewer, mime).isAccepted()
    assert viewer.image_to_base64() == before
    assert viewer.image_error_dialog.isVisible()


def test_blank_server_image_clears_old_preview(qtbot):
    viewer = DragAndDropViewer(None)
    qtbot.addWidget(viewer)
    pixmap = QtGui.QPixmap(32, 32)
    pixmap.fill(QtGui.QColor("red"))
    viewer.ddi.set_image(pixmap)
    viewer.base64_to_image(" ")
    assert viewer.image_to_base64() == ""


def test_saved_encoding_reuses_original_preview_but_not_a_replacement(qtbot, monkeypatch):
    viewer = DragAndDropViewer(None)
    qtbot.addWidget(viewer)
    source = QtGui.QPixmap(2400, 1800)
    source.fill(QtGui.QColor("blue"))
    viewer.ddi.set_image(source)
    encoded = viewer.image_to_base64()
    viewer.remember_image_encoding(encoded, source.cacheKey())
    assert viewer.ddi.preview_pixmap.width() <= 1600
    assert viewer.ddi.preview_pixmap.height() <= 1200
    original_key = viewer.ddi.pixmap.cacheKey()
    with monkeypatch.context() as patch:
        patch.setattr(base64, "b64decode", lambda *args: pytest.fail("Unchanged image was decoded again"))
        viewer.base64_to_image(encoded)
    assert viewer.ddi.pixmap.cacheKey() == original_key
    replacement = QtGui.QPixmap(20, 20)
    replacement.fill(QtGui.QColor("red"))
    viewer.ddi.set_image(replacement)
    viewer.remember_image_encoding(encoded, original_key)
    viewer.base64_to_image(encoded)
    assert viewer.ddi.pixmap.size() == source.size()


def test_clear_image_resets_preview_and_file_path_and_allows_replacement(qtbot):
    viewer = DragAndDropViewer(None)
    qtbot.addWidget(viewer)
    pixmap = QtGui.QPixmap(32, 32)
    pixmap.fill(QtGui.QColor("red"))
    viewer.ddi.set_image(pixmap)
    viewer.ddi.file_path = "banner.png"
    viewer.clear_image()
    viewer.resize(200, 100)
    assert viewer.ddi.pixmap is None
    assert viewer.ddi.get_file_path() is None
    preview = QtWidgets.QLabel.pixmap(viewer.ddi)
    assert preview is None or preview.isNull()
    assert viewer.image_to_base64() == ""
    viewer.clear_image()
    mime = QtCore.QMimeData()
    mime.setImageData(pixmap)
    assert drop(viewer, mime).isAccepted()
    assert viewer.ddi.pixmap.toImage() == pixmap.toImage()


@pytest.mark.parametrize("dimensions", [(2000, 500), (500, 2000), (20, 20)])
def test_preview_fits_resizing_display_without_changing_saved_image(qtbot, dimensions):
    from PyQt6.QtWidgets import QLabel
    viewer = DragAndDropViewer(None)
    qtbot.addWidget(viewer)
    source = QtGui.QPixmap(*dimensions)
    source.fill(QtGui.QColor("blue"))
    viewer.ddi.set_image(source)
    original = viewer.image_to_base64()
    viewer.show()
    for width, height in [(300, 120), (170, 210), (400, 160)]:
        viewer.resize(width, height)
        qtbot.waitUntil(lambda: viewer.ddi.size() == viewer.viewport().size())
        preview = QLabel.pixmap(viewer.ddi)
        target = viewer.ddi.contentsRect().size()
        expected = source.size().scaled(target, QtCore.Qt.AspectRatioMode.KeepAspectRatio)
        assert preview.size() == expected
        assert preview.width() <= target.width()
        assert preview.height() <= target.height()
        assert viewer.image_to_base64() == original
