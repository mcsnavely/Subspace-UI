import base64
import threading
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import Mock

from PyQt6 import QtCore, QtGui

from model.welcome_asset_model import WelcomeAssetModel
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
