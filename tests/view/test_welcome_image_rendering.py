# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import threading
from pathlib import Path
from random import Random
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import Mock

from PyQt6 import QtCore, QtGui
import pytest

from model.welcome_asset_model import WelcomeAssetModel
from view.custom_ui_components.welcome.feed_editor import FeedMarkup, MAX_IMAGE_BYTES, card_colors, encode_image
from view.custom_ui_components.welcome.welcome_widget import WelcomeWidget, prepare_welcome


def asset(content, sequence=1):
    return SimpleNamespace(content=content, sequence=sequence)


def encoded_image():
    image = QtGui.QImage(2400, 1800, QtGui.QImage.Format.Format_RGB32)
    image.fill(QtGui.QColor("blue"))
    buffer = QtCore.QBuffer()
    buffer.open(QtCore.QIODevice.OpenModeFlag.WriteOnly)
    assert image.save(buffer, "PNG")
    return base64.b64encode(buffer.data()).decode()


def test_inline_images_are_deduplicated_and_bounded_without_changing_originals():
    source = "data:image/png;base64," + encoded_image()
    assets = [asset(f'<h1>Welcome</h1><img src="{source}"/><img src="{source}"/>')]
    content, images = prepare_welcome(assets)
    assert source not in content and content.count("subspace-welcome:/image-0") == 2
    assert len(images) == 1
    image = next(iter(images.values()))
    assert image.width() == 1600 and image.height() == 1200
    assert source in assets[0].content


def test_feed_image_encoding_downscales_a_large_png_to_fit_upload_limit():
    pixels = Random(42).randbytes(1024 * 512 * 3)
    original = QtGui.QImage(pixels, 1024, 512, 1024 * 3, QtGui.QImage.Format.Format_RGB888)

    encoded = base64.b64decode(encode_image(original))
    decoded = QtGui.QImage.fromData(encoded, "PNG")

    assert 0 < len(encoded) <= MAX_IMAGE_BYTES
    assert 0 < decoded.width() < original.width()
    assert decoded.width() == 2 * decoded.height()


def test_feed_renders_post_and_comment_markup_as_literal_text():
    document = QtGui.QTextDocument()
    markup = FeedMarkup(document)
    text = '<a href="subspace-feed:/delete">not a button</a>'
    card = {"title": "<Draft>", "body": text, "createdAt": "2026-01-01T00:00:00Z", "authorName": "<Card author>",
            "images": [], "likes": 2, "dislikes": 1,
            "comments": [{"body": text, "images": [], "createdAt": "2026-01-01T01:00:00Z",
                          "authorName": "<Comment author>"}]}
    document.setHtml(markup.card_body(card) + markup.comments(card))

    assert "<Draft>" in document.toPlainText()
    assert "<Card author> ·" in document.toPlainText()
    assert "<Comment author> ·" in document.toPlainText()
    assert document.toPlainText().count(text) == 2
    assert 'href="subspace-feed:/delete"' not in document.toHtml()


@pytest.mark.parametrize("color", ["#ffffff", "#000000", "#757575", "#767676", "#ff0000", "#0000ff", None])
def test_feed_card_text_meets_wcag_contrast(color):
    background, foreground = card_colors(color)

    def luminance(rgb):
        red, green, blue = (int(rgb[index:index + 2], 16) / 255 for index in (1, 3, 5))
        return sum(weight * (channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4)
                   for weight, channel in ((0.2126, red), (0.7152, green), (0.0722, blue)))

    dark, light = sorted(map(luminance, (background, foreground)))
    assert (light + 0.05) / (dark + 0.05) >= 4.5


def test_refresh_keeps_ui_responsive_and_latest_content_wins(qtbot, monkeypatch):
    model = WelcomeAssetModel()
    session = SimpleNamespace(welcome_asset_model=model, remote_system_connected=Mock())
    monkeypatch.setattr(
        "view.custom_ui_components.welcome.welcome_widget.SessionFactory.instance",
        Mock(return_value=Mock(get_session=Mock(return_value=session))))
    view = WelcomeWidget("session", Mock(), None)
    qtbot.addWidget(view)
    view.show()
    gate = threading.Event()
    started = threading.Event()
    gui_thread = threading.get_ident()

    def prepare(assets):
        assert threading.get_ident() != gui_thread
        started.set()
        if not gate.wait(5):
            raise TimeoutError("Render test gate was not released")
        return prepare_welcome(assets)

    monkeypatch.setattr("view.custom_ui_components.welcome.welcome_widget.prepare_welcome", prepare)
    source = "data:image/png;base64," + encoded_image()
    start = perf_counter()
    try:
        model.contents = [asset(f'<h1>Old</h1><img src="{source}"/>')]
        assert perf_counter() - start < 0.5
        qtbot.waitUntil(started.is_set)
        heartbeat = []
        QtCore.QTimer.singleShot(0, lambda: heartbeat.append(True))
        qtbot.waitUntil(lambda: bool(heartbeat), timeout=500)
        model.contents = [asset(f'<h1>Latest</h1><img src="{source}"/>')]
    finally:
        gate.set()
        qtbot.waitUntil(lambda: view.render_worker is None, timeout=5000)
    assert "Latest" in view.remote_content_window.toPlainText()
    assert source not in view.remote_content_window.toHtml()
    resource = view.remote_content_window.document().resource(
        QtGui.QTextDocument.ResourceType.ImageResource, QtCore.QUrl("subspace-welcome:/image-0"))
    assert isinstance(resource, (QtGui.QImage, QtGui.QPixmap))
    assert resource.width() == 1600


def test_invalid_image_shows_error_instead_of_aborting(qtbot, monkeypatch):
    model = WelcomeAssetModel()
    session = SimpleNamespace(welcome_asset_model=model, remote_system_connected=Mock())
    monkeypatch.setattr(
        "view.custom_ui_components.welcome.welcome_widget.SessionFactory.instance",
        Mock(return_value=Mock(get_session=Mock(return_value=session))))
    view = WelcomeWidget("session", Mock(), None)
    qtbot.addWidget(view)
    model.contents = [asset('<img src="data:image/png;base64,bm90LWFuLWltYWdl"/>')]
    qtbot.waitUntil(lambda: view.render_worker is None)
    assert "Unable to render welcome content" in view.remote_content_window.toPlainText()


def test_sample_welcome_pages_render_with_every_inline_image():
    pages = sorted((Path(__file__).parents[1] / "resources" / "welcome").glob("*.html"))
    assert len(pages) == 4
    assets = [asset(page.read_text(encoding="utf-8"), sequence) for sequence, page in enumerate(pages, 1)]
    content, images = prepare_welcome(assets)
    assert "data:image" not in content and images
    assert all(not image.isNull() for image in images.values())

    document = QtGui.QTextDocument()
    document.setHtml(content)
    text = document.toPlainText()
    feed_entries = [
        "Electric Gypsy Daily Feed",
        "New Year's Eve in the Lobby",
        "New Topic opens over the dashboard",
        "A macOS menu-bar app for server operators",
        "Six Degrees search is working again",
    ]
    positions = [text.index(entry) for entry in feed_entries]
    assert positions == sorted(positions)
