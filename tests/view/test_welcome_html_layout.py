# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
from pathlib import Path

import pytest
from PyQt6 import QtCore, QtGui, QtWidgets

from utils.welcome_html_layout import HtmlLayout, welcome_layout_html
from utils.welcome_placeholders import replace_image_sources
from view.custom_ui_components.admin.welcome_editor import PREVIEW_IMAGE_SCHEME, PlaceholderPreview
from view.custom_ui_components.admin.welcome_html_editor import ITEM_ROLE, WelcomeHtmlEditor
from view.custom_ui_components.welcome.web_links import open_web_link


def contents(layout, block):
    return HtmlLayout(layout.source[block.open_end:block.close_start], block.tag)


def test_visual_changes_preserve_unmanaged_html_and_inline_css():
    head = '<!doctype html><html><head><style>.intro { font-weight: bold; }</style></head><body>'
    opaque = "<!-- keep this -->\n"
    script = '<script>const text = "<p>Not an element</p>";</script>'
    source = (head + opaque + '<h2 style="background-image:url(data:image/png;base64,abc);color: navy">'
              '{{SystemName}}</h2>\n<p id="second">Second</p>' + script + "</body></html>")
    root = HtmlLayout(source)
    html = contents(root, root.blocks[0])
    assert [block.tag for block in html.blocks] == ["head", "body"]
    assert html.move(0, 2) == html.source
    head_layout = contents(html, html.blocks[0])
    assert [block.tag for block in head_layout.blocks] == ["style"]
    layout = contents(html, html.blocks[1])
    assert [block.tag for block in layout.blocks] == ["h2", "p", "script"]
    before, after = source.split(layout.source)
    edited = layout.blocks[0].edit(layout.source, styles={"color": "white"})
    assert 'background-image:url(data:image/png;base64,abc); color: white' in edited
    transformed = HtmlLayout(edited, "body").move(1, 0)
    assert transformed.startswith(opaque)
    assert transformed.index('id="second"') < transformed.index("{{SystemName}}")
    assert transformed.endswith(script)
    assert before + HtmlLayout(transformed, "body").insert(3, "<hr>") + after == (
        head + transformed + "<hr>\n</body></html>")


@pytest.mark.parametrize("filename", ["01_electric_gypsy_intro", "02_home_base", "03_hours_and_help", "04_daily_feed"])
def test_existing_welcome_templates_expose_tables_rows_and_cells(filename):
    source = (Path(__file__).parents[1] / "resources" / "welcome" / f"{filename}.html").read_text()
    root = HtmlLayout(source)
    html, = root.blocks
    assert html.tag == "html"
    document = contents(root, html)
    body = next(block for block in document.blocks if block.tag == "body")
    body_layout = contents(document, body)
    table, = body_layout.blocks
    assert table.tag == "table"
    rows = contents(body_layout, table)
    assert len(rows.blocks) > 1
    row = rows.blocks[0]
    cell = contents(rows, row).blocks[0]
    assert row.tag == "tr" and cell.tag == "td"


def test_document_and_legacy_options_keep_their_own_source_ranges():
    root = HtmlLayout("<html><head><title>Literal <b>title</title><body><select>"
                      "<optgroup label=A><option>First<option>Second<optgroup label=B><option>Third")
    html = contents(root, root.blocks[0])
    head, body = html.blocks
    assert head.tag == "head" and head.end == body.start
    head_layout = contents(html, head)
    title, = head_layout.blocks
    assert contents(head_layout, title).source == "Literal <b>title"
    body_layout = contents(html, body)
    select = contents(body_layout, body_layout.blocks[0])
    first, second = select.blocks
    assert first.end == second.start
    options = contents(select, first)
    assert [contents(options, block).source for block in options.blocks] == ["First", "Second"]


def test_design_thumbnails_render_placeholder_and_inline_images(qtbot):
    image = QtGui.QImage(800, 640, QtGui.QImage.Format.Format_RGB32)
    image.fill(QtGui.QColor("#af27e3"))
    buffer = QtCore.QBuffer()
    assert buffer.open(QtCore.QIODevice.OpenModeFlag.WriteOnly)
    assert image.save(buffer, "PNG")
    encoded = base64.b64encode(buffer.data()).decode()
    preview = PlaceholderPreview()
    preview.set_image_values({"Banner": encoded})
    parent = QtWidgets.QWidget()
    qtbot.addWidget(parent)
    source = (f'<img src="data:image/png;base64,{{{{Banner}}}}" width="800" height="640">'
              f'<img src="data:image/png;base64,{encoded}" width="800" height="640">')
    editor = WelcomeHtmlEditor(source, preview, lambda html: replace_image_sources(
        html, {"Banner": f"{PREVIEW_IMAGE_SCHEME}:Banner"}), parent)
    editor.show()
    for row in range(2):
        item = editor.canvas.topLevelItem(row)
        document = item.data(0, ITEM_ROLE + 1)
        name = document.begin().begin().fragment().charFormat().toImageFormat().name()
        resolved = document.resource(QtGui.QTextDocument.ResourceType.ImageResource, QtCore.QUrl(name))
        assert isinstance(resolved, (QtGui.QImage, QtGui.QPixmap)) and resolved.size() == image.size()
        editor.canvas.scrollToItem(item)
        bounds = editor.canvas.visualItemRect(item)
        thumbnail = editor.canvas.viewport().grab(bounds).toImage()
        assert thumbnail.pixelColor(30, 45).name() == "#af27e3"
        assert thumbnail.pixelColor(30, thumbnail.height() - 15).name() != "#af27e3"
    assert editor.source.toPlainText() == source


def test_design_tree_keeps_the_expanded_branch_when_reordered(qtbot):
    parent = QtWidgets.QWidget()
    qtbot.addWidget(parent)
    source = "<section><p>First</p></section><section><p>Second</p></section>"
    editor = WelcomeHtmlEditor(source, QtWidgets.QTextBrowser(), lambda html: html, parent)
    editor.show()
    canvas = editor.canvas
    canvas.setCurrentItem(canvas.topLevelItem(1))
    qtbot.keyClick(canvas, QtCore.Qt.Key.Key_Right)
    assert canvas.currentItem().isExpanded()
    assert not canvas.topLevelItem(0).isExpanded()
    editor.move_selected(-1)
    first = canvas.topLevelItem(0)
    assert canvas.currentItem() is first and first.isExpanded()
    assert first.child(0).data(0, ITEM_ROLE + 1).toPlainText() == "Second"
    assert not canvas.topLevelItem(1).isExpanded()
    assert editor.source.toPlainText().startswith("<section><p>Second</p></section>")
    qtbot.keyClick(canvas, QtCore.Qt.Key.Key_Left)
    assert not first.isExpanded() and canvas.visualItemRect(first.child(0)).isEmpty()


def test_legacy_implicit_closing_keeps_sibling_cells_separate_and_inserts_valid_rows():
    source = "<tr><td>First<td>Second<tr><td>Third"
    rows = HtmlLayout(source, "tbody")
    first, second = rows.blocks
    cells = HtmlLayout(source[first.open_end:first.close_start], "tr")
    assert [cells.source[block.open_end:block.close_start] for block in cells.blocks] == ["First", "Second"]
    assert source[second.open_end:second.close_start] == "<td>Third"
    assert rows.insert(1, "<h2>Added</h2>") == (
        "<tr><td>First<td>Second<tr><td><h2>Added</h2></td></tr>\n<tr><td>Third")
    assert cells.move(0, 2).endswith("<td>First</td>\n")


def test_rendered_qt_layout_honors_visual_size_and_keeps_source_markup(qapp):
    source = '<div data-subspace-size="1" style="width: 50%; height: 125px"><p>Welcome</p></div>'
    document = QtGui.QTextDocument()
    document.setTextWidth(500)
    document.setHtml(welcome_layout_html(source))
    assert document.toPlainText().replace("\ufffc", "").strip() == "Welcome"
    table, = document.rootFrame().childFrames()
    assert 240 <= document.documentLayout().frameBoundingRect(table).width() <= 250
    assert document.size().height() >= 125


def test_only_web_links_are_dispatched_to_the_default_browser(qtbot, monkeypatch):
    parent = QtWidgets.QWidget()
    qtbot.addWidget(parent)
    urls = []
    monkeypatch.setattr(QtGui.QDesktopServices, "openUrl", lambda url: urls.append(url.toString()) or True)
    assert not open_web_link(QtCore.QUrl("file:///example.html"), parent)
    assert not open_web_link(QtCore.QUrl("subspace-feed:/button"), parent)
    assert open_web_link(QtCore.QUrl("https://example.com/"), parent)
    assert urls == ["https://example.com/"]


def test_editor_offers_help_about(qtbot):
    parent = QtWidgets.QWidget()
    qtbot.addWidget(parent)
    editor = WelcomeHtmlEditor("<p>Hi</p>", QtWidgets.QTextBrowser(), lambda html: html, parent)
    assert editor.about_action.text() == "About SubSpace Welcome HTML Editor"
