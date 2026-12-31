# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import importlib
import json
import shutil
import zipfile

from PyQt6 import QtCore, QtGui
import pytest

from plugins.registry import PluginRegistry
from plugins.bundle import read_bundle


BUILDER = importlib.import_module("examples.system-graffiti.build")


class Context(QtCore.QObject):
    response = QtCore.pyqtSignal(str, object)
    error = QtCore.pyqtSignal(str, str)

    def __init__(self):
        super().__init__()
        self.requests = []

    def request(self, action, payload):
        self.requests.append((action, payload))


@pytest.fixture
def graffiti(qtbot, tmp_path):
    directory = tmp_path / "subspace.system-graffiti"
    directory.mkdir()
    shutil.copyfile(BUILDER.EXAMPLE / "plugin.json", directory / "plugin.json")
    BUILDER.prepare_client(directory / "client")
    registry = PluginRegistry(tmp_path)
    registry.discover()
    assert registry.errors == {}
    manifest = json.loads((directory / "plugin.json").read_text())
    widget_class = registry.resolve(manifest)
    context = Context()
    widget = widget_class(context)
    qtbot.addWidget(widget)
    return widget, context


ENTRY = {"id": 1, "site": "https://example.com", "name": "My System",
         "ip": "192.0.2.1", "port": 1776, "description": "A friendly place"}


def test_wall_lists_and_searches_with_real_ansi_colors_and_centered_bricks(qtbot, graffiti):
    widget, context = graffiti
    widget.resize(850, 600)
    widget.show()
    qtbot.waitUntil(lambda: bool(context.requests))
    assert context.requests == [("LIST_ALL", {})]
    context.response.emit("LIST_ALL", {"entries": [ENTRY]})
    assert "My System" in widget.terminal.toPlainText()
    assert "192.0.2.1:1776" in widget.terminal.toPlainText()
    line = next(line for line in widget.terminal.toPlainText().splitlines() if "My System" in line)
    assert line.startswith("|##|") or line.lstrip().startswith("|##|")
    content = line[line.index("|##|") + 4:line.rindex("|##|")]
    left = len(content) - len(content.lstrip())
    right = len(content) - len(content.rstrip())
    assert abs(left - right) <= 1
    assert any(cell.style.foreground == "#ff5555" for row in widget.terminal.screen for cell in row)
    assert any(cell.style.foreground == "#55ffff" for row in widget.terminal.screen for cell in row)
    assert "\x1b" not in widget.terminal.toPlainText()
    assert QtGui.QFontInfo(widget.terminal.font()).fixedPitch()
    right_edges = []
    block = widget.terminal.document().begin()
    while block.isValid():
        text = block.text()
        if "|##|" in text:
            right_edges.append(block.layout().lineAt(0).cursorToX(text.rindex("|##|"))[0])
        block = block.next()
    assert max(right_edges) - min(right_edges) < 1
    widget.search_input.setText("friendly")
    qtbot.mouseClick(widget.search_button, QtCore.Qt.MouseButton.LeftButton)
    assert context.requests[-1] == ("SEARCH", {"query": "friendly"})
    context.response.emit("SEARCH", {"entries": []})
    assert "No matching sites." in widget.terminal.toPlainText()
    qtbot.mouseClick(widget.list_button, QtCore.Qt.MouseButton.LeftButton)
    assert context.requests[-1] == ("LIST_ALL", {})
    context.response.emit("LIST_ALL", {"entries": []})
    assert "wall is empty" in widget.terminal.toPlainText()


def fill_editor(editor, entry=ENTRY):
    for key, field in editor.fields.items():
        field.setText(entry[key])
    editor.port.setValue(entry["port"])


def test_add_screen_retains_fields_on_failure_and_refreshes_only_after_confirmation(qtbot, graffiti):
    widget, context = graffiti
    widget.open_editor()
    editor = widget.editor
    fill_editor(editor)
    qtbot.mouseClick(editor.save_button, QtCore.Qt.MouseButton.LeftButton)
    assert context.requests[-1] == ("ADD", {key: ENTRY[key] for key in ("site", "name", "ip", "port", "description")})
    assert not editor.save_button.isEnabled()
    context.error.emit("ADD", "Storage unavailable")
    assert editor.isVisible()
    assert editor.error.text() == "Storage unavailable"
    assert editor.fields["name"].text() == "My System"
    assert editor.save_button.isEnabled()
    qtbot.mouseClick(editor.save_button, QtCore.Qt.MouseButton.LeftButton)
    context.response.emit("ADD", {"entry": ENTRY})
    assert not editor.isVisible()
    assert all(not field.text() for field in editor.fields.values())
    assert context.requests[-1] == ("LIST_ALL", {})
    context.response.emit("LIST_ALL", {"entries": [ENTRY]})
    assert "My System" in widget.terminal.toPlainText()


@pytest.mark.parametrize(("field", "value"), [
    ("name", ""), ("site", "file:///private"), ("site", "https://[invalid"),
    ("site", "https://example.com:65536"), ("site", "https://@example.com"),
    ("ip", "localhost"), ("ip", "192.0.02.1"), ("description", "\x1b[31mtest"),
])
def test_editor_rejects_invalid_values_without_request(qtbot, graffiti, field, value):
    widget, context = graffiti
    widget.open_editor()
    fill_editor(widget.editor)
    widget.editor.fields[field].setText(value)
    widget.editor.save()
    assert context.requests == []
    assert widget.editor.error.text()


def test_malformed_responses_surface_error_and_leave_old_wall(graffiti):
    widget, context = graffiti
    widget.list_all()
    context.response.emit("LIST_ALL", {"entries": [ENTRY]})
    widget.list_all()
    context.response.emit("LIST_ALL", {"entries": [{}]})
    assert "invalid" in widget.status.text()
    assert widget.entries == [ENTRY]
    assert not widget.busy
    context.error.emit("SEARCH", "Unrelated response")
    assert "invalid" in widget.status.text()


@pytest.mark.parametrize("malformed", [
    {}, {"port": "1776"}, {"port": True}, {"port": 1.5}, {"port": 0},
    {"ip": None}, {"name": []}, {"description": 7},
])
def test_malformed_entry_types_preserve_previous_wall(graffiti, malformed):
    widget, context = graffiti
    widget.list_all()
    context.response.emit("LIST_ALL", {"entries": [ENTRY]})
    original = widget.terminal.toPlainText()
    widget.list_all()
    context.response.emit("LIST_ALL", {"entries": [{**ENTRY, **malformed} if malformed else {}]})
    assert widget.entries == [ENTRY]
    assert widget.terminal.toPlainText() == original
    assert "invalid" in widget.status.text()
    assert not widget.busy


def test_busy_and_failed_search_do_not_relabel_previous_results(graffiti):
    widget, context = graffiti
    widget.list_all()
    context.response.emit("LIST_ALL", {"entries": [ENTRY]})
    widget.search_input.setText("pending")
    widget.search()
    widget.search_input.setText("ignored")
    widget.search()
    widget.list_all()
    assert context.requests[-1] == ("SEARCH", {"query": "pending"})
    assert widget.query == ""
    context.error.emit("SEARCH", "Search failed")
    widget.redraw()
    assert widget.query == ""
    assert "ALL SITES" in widget.terminal.toPlainText()


def test_bundle_is_versioned_self_contained_and_includes_documentation(tmp_path):
    jar = tmp_path / "plugin.jar"
    with zipfile.ZipFile(jar, "w") as archive:
        archive.writestr("example/systemgraffiti/GraffitiProvider.class", b"fixture")
    output = BUILDER.build(jar, tmp_path / "dist/system-graffiti.zip")
    assert output.name == "system-graffiti-2.0.0.zip"
    assert read_bundle(output)["key"] == "subspace.system-graffiti"
    with zipfile.ZipFile(output) as archive:
        assert {"plugin.json", "server/plugin.jar", "client/graffiti.py",
                "client/ansi_terminal.py", "client/README.md"}.issubset(archive.namelist())
        assert "Install Server + Client" in archive.read("client/README.md").decode()
        assert not any("__pycache__" in name or name.endswith(".pyc") for name in archive.namelist())
    with pytest.raises(FileExistsError):
        BUILDER.build(jar, tmp_path / "dist/system-graffiti.zip")


def test_distributed_bundle_manifest_matches_source():
    manifest = json.loads((BUILDER.EXAMPLE / "plugin.json").read_text(encoding="utf-8"))
    bundle = BUILDER.EXAMPLE / "dist" / f"system-graffiti-{manifest['version']}.zip"
    assert read_bundle(bundle) == manifest


def test_oversized_ansi_wall_is_written_in_chunks_without_losing_sites(graffiti):
    widget, context = graffiti
    module = importlib.import_module(type(widget).__module__)
    sites = [dict(ENTRY, name="Site " + str(index), description="x" * 1000) for index in range(80)]
    assert len("\r\n".join(module.wall_lines(sites, 24))) > 262144
    widget.list_all()
    context.response.emit("LIST_ALL", {"entries": sites})
    text = widget.terminal.toPlainText()
    assert "Site 0" in text and "Site 79" in text
    assert "80 site(s)" in text
    assert "\x1b" not in text


def test_wide_wall_is_centered_with_equal_margins_and_unicode_cell_widths(graffiti):
    widget, context = graffiti
    module = importlib.import_module(type(widget).__module__)
    lines = module.wall_lines([dict(ENTRY, name="\u754c e\u0301")], 140)
    widget.terminal.columns = 140
    widget.terminal.rows = len(lines)
    widget.terminal.reset_terminal()
    widget.terminal.write_ansi("\r\n".join(lines))
    for cells in widget.terminal.screen:
        assert all(cell.text == " " for cell in cells[:20])
        assert all(cell.text == " " for cell in cells[-20:])
        assert module.display_width("".join(cell.text for cell in cells)) == 140
        assert cells[20].style.foreground == "#ff5555"
        assert cells[119].style.foreground == "#ff5555"


def test_wall_reflows_all_entries_and_neutralizes_control_text(qtbot, graffiti):
    widget, context = graffiti
    module = importlib.import_module(type(widget).__module__)
    text = dict(ENTRY, name="Wide \u754c e\u0301", description="x" * 200 + "\x1b[2J<img>")
    lines = module.wall_lines([text], 32)
    visible = ["".join(cell.text for cell in row) for row in widget.terminal.screen]
    assert visible
    widget.list_all()
    context.response.emit("LIST_ALL", {"entries": [text] * 50})
    widget.resize(400, 300)
    widget.show()
    qtbot.wait(30)
    assert "50 site(s)" in widget.terminal.toPlainText()
    assert widget.terminal.verticalScrollBar().maximum() > 0
    assert "Wide" in widget.terminal.toPlainText()
    assert "[2J<img" in widget.terminal.toPlainText()
    assert module.display_width("e\u0301\u754c") == 3
    assert len(lines) > 8
