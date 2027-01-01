# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64

import pytest
from PyQt6 import QtGui
from PyQt6.QtTest import QSignalSpy

from model.avatars_model import AvatarsModel
from utils.avatar import (AvatarError, MAX_ENCODED_AVATAR_CHARS, avatar_pixmap, encode_avatar_file,
                          encode_avatar_image, initials)


def solid_image(width, height, color="red"):
    image = QtGui.QImage(width, height, QtGui.QImage.Format.Format_RGB32)
    image.fill(QtGui.QColor(color))
    return image


def noisy_image(edge):
    image = QtGui.QImage(edge, edge, QtGui.QImage.Format.Format_RGB32)
    state = 12345
    for y in range(edge):
        for x in range(edge):
            state = (state * 1103515245 + 12345) & 0x7FFFFFFF
            image.setPixel(x, y, state | 0xFF000000)
    return image


def decode(encoded):
    image = QtGui.QImage()
    assert image.loadFromData(base64.b64decode(encoded))
    return image


def test_encoding_crops_to_a_square_and_fits_the_server_limit():
    encoded = encode_avatar_image(solid_image(400, 200))
    image = decode(encoded)
    assert image.width() == image.height() == 128
    assert len(encoded) <= MAX_ENCODED_AVATAR_CHARS


def test_small_images_are_not_enlarged():
    image = decode(encode_avatar_image(solid_image(40, 40)))
    assert (image.width(), image.height()) == (40, 40)


def test_detailed_images_are_downscaled_until_they_fit(monkeypatch):
    full = encode_avatar_image(noisy_image(300))
    monkeypatch.setattr("utils.avatar.MAX_ENCODED_AVATAR_CHARS", len(full) - 1)
    encoded = encode_avatar_image(noisy_image(300))
    assert len(encoded) < len(full)
    assert decode(encoded).width() < 128


def test_images_that_cannot_fit_are_rejected(monkeypatch):
    monkeypatch.setattr("utils.avatar.MAX_ENCODED_AVATAR_CHARS", 10)
    with pytest.raises(AvatarError, match="too detailed"):
        encode_avatar_image(solid_image(200, 200))


def test_unreadable_images_are_rejected(tmp_path):
    with pytest.raises(AvatarError, match="not a readable image"):
        encode_avatar_image(QtGui.QImage())
    broken = tmp_path / "broken.png"
    broken.write_bytes(b"not an image")
    with pytest.raises(AvatarError):
        encode_avatar_file(str(broken))


def test_files_are_encoded(tmp_path):
    path = tmp_path / "face.png"
    assert solid_image(64, 64, "blue").save(str(path))
    assert decode(encode_avatar_file(str(path))).width() == 64


@pytest.mark.parametrize("name,expected", [
    ("Ada Lovelace", "AL"), ("grace_hopper", "GH"), ("plato", "P"), ("  ", "?"), (None, "?"),
    ("Mary Jane Watson", "MW")])
def test_initials(name, expected):
    assert initials(name) == expected


def test_pixmap_shows_the_image_inside_a_circle(qtbot):
    pixmap = avatar_pixmap(encode_avatar_image(solid_image(64, 64, "#00ff00")), "Ada", 40)
    image = pixmap.toImage()
    assert pixmap.devicePixelRatio() == 2
    assert image.width() == 80
    assert image.pixelColor(40, 40) == QtGui.QColor("#00ff00")
    assert image.pixelColor(1, 1).alpha() == 0


@pytest.mark.parametrize("encoded", [None, "", "!!not base64!!", base64.b64encode(b"junk").decode()])
def test_pixmap_falls_back_to_initials(qtbot, encoded):
    pixmap = avatar_pixmap(encoded, "Ada Lovelace", 40, QtGui.QColor("#112233"))
    image = pixmap.toImage()
    assert image.pixelColor(10, 40) == QtGui.QColor("#112233")
    assert image.pixelColor(1, 1).alpha() == 0


def test_pixmap_uses_a_default_fallback_color(qtbot):
    image = avatar_pixmap(None, "Ada", 40).toImage()
    assert image.pixelColor(10, 40) == QtGui.QColor("#5e6ad2")


def test_model_stores_avatars_per_session_and_announces_changes():
    model = AvatarsModel()
    spy = QSignalSpy(model.avatars_changed)
    assert model.get("s1", 5) is None
    assert model.get("s1", None) is None
    assert model.get("s1", "") is None
    model.update("s1", {"5": "abc", 6: None, 7: ""})
    assert model.get("s1", 5) == "abc"
    assert model.get("s1", "5") == "abc"
    assert model.get("s1", 6) is None
    assert model.get("s1", 7) is None
    assert model.get("s2", 5) is None
    model.clear("s1")
    model.clear("s1")
    assert model.get("s1", 5) is None
    assert [call[0] for call in spy] == ["s1", "s1"]
