# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import json
from types import SimpleNamespace

import pytest
from PyQt6 import QtGui

from controller.services.session.session_factory import SessionFactory
from controller.welcome_controller import WelcomeController
from model.welcome_asset_model import WelcomeAssetModel
from model.welcome_placeholder_model import WelcomePlaceholderModel
from utils.utilities import encode
from utils.welcome_placeholders import substitute_placeholders


class FakeNetwork:
    def __init__(self):
        self.listeners = []

    def add_message_listener(self, matcher, callback, is_transient=False):
        self.listeners.append((matcher, callback))

    def deliver(self, message: dict) -> None:
        raw = json.dumps(message)
        for matcher, callback in list(self.listeners):
            if matcher.matches(raw):
                callback(raw.encode("utf-8"))


class FakeWelcomeService:
    def __init__(self, network):
        self.network = network
        self.calls = []

    def __getattr__(self, name):
        return lambda *args: self.calls.append((name,) + args)


def fake_session(network):
    return SimpleNamespace(id="S1", network=network, welcome_asset_model=WelcomeAssetModel(),
                           welcome_template_model=WelcomeAssetModel(),
                           welcome_placeholder_model=WelcomePlaceholderModel())


@pytest.fixture
def setup():
    SessionFactory.reset()
    network = FakeNetwork()
    session = fake_session(network)
    SessionFactory.instance().all_sessions["S1"] = session
    service = FakeWelcomeService(network)
    controller = WelcomeController(service)
    yield controller, service, network, session
    SessionFactory.instance().all_sessions.clear()
    SessionFactory.reset()


def response(action, payload, request_id="S1", code="OK"):
    return {"requestId": request_id, "targetAction": action, "responseCode": code, "payload": payload}


def test_substitute_placeholders_matches_server_semantics():
    values = {"SystemName": "Black Ice", "Motto": "$1 \\o/", "Empty": ""}
    text = "{{SystemName}} | {{ Motto }} | [{{Empty}}] | {{Unknown}} | {SystemName} | {{Has Space}}"
    assert substitute_placeholders(text, values) == \
        "Black Ice | $1 \\o/ | [] | {{Unknown}} | {SystemName} | {{Has Space}}"
    assert substitute_placeholders("{{A}}", {"A": "{{B}}", "B": "no"}) == "{{B}}"
    assert substitute_placeholders(None, values) == ""
    assert substitute_placeholders("{{SystemName}}", {}) == "{{SystemName}}"


def test_placeholders_are_cached_until_forced(setup):
    controller, service, network, session = setup
    controller.get_welcome_placeholders("S1")
    assert service.calls == [("get_welcome_placeholders", "S1")]

    network.deliver(response("GET_WELCOME_PLACEHOLDERS", encode(json.dumps({"SystemName": "Black Ice", "X": None}))))
    assert session.welcome_placeholder_model.loaded
    assert session.welcome_placeholder_model.contents == {"SystemName": "Black Ice", "X": ""}

    controller.get_welcome_placeholders("S1")
    assert len(service.calls) == 1
    controller.get_welcome_placeholders("S1", force=True)
    assert len(service.calls) == 2


def test_property_edit_invalidates_and_refreshes_loaded_placeholders(setup):
    controller, service, network, session = setup
    session.welcome_placeholder_model.contents = {"SystemName": "Old"}

    network.deliver(response("SET_PROPERTIES_BY_ID", "", request_id="update_user_1"))
    assert service.calls == []
    network.deliver(response("SET_PROPERTIES_BY_ID", "", request_id="chg_prop", code="FORBIDDEN"))
    assert service.calls == []

    network.deliver(response("SET_PROPERTIES_BY_ID", "", request_id="upd_sys_prop_1"))
    assert service.calls == [("get_welcome_placeholders", "S1")]
    assert not session.welcome_placeholder_model.loaded


def test_property_edit_refreshes_live_welcome_and_skips_unloaded_cache(setup):
    controller, service, network, session = setup
    session.welcome_asset_model.contents = ["asset"]
    network.deliver(response("CREATE_NAMED_PROPERTIES", "", request_id="add_prop"))
    assert service.calls == [("get_all_welcome_assets", "S1")]


def test_templates_go_to_template_model_only(setup):
    controller, service, network, session = setup
    payload = encode(json.dumps([{"id": 7, "sequence": 1, "contentType": 1, "content": encode("Hi {{SystemName}}")}]))
    network.deliver(response("GET_ALL_WELCOME_TEMPLATES", payload))
    assert [a.content for a in session.welcome_template_model.contents] == ["Hi {{SystemName}}"]
    assert session.welcome_asset_model.contents == []


def test_welcome_edit_refreshes_assets_and_templates(setup):
    controller, service, network, session = setup
    network.deliver(response("UPDATE_WELCOME_ENTRY", ""))
    assert service.calls == [("get_all_welcome_assets", "S1"), ("get_all_welcome_templates", "S1")]


def test_editor_lists_placeholders_and_previews_substituted_content(qtbot, setup):
    from view.custom_ui_components.admin.welcome_editor import WelcomeEditWindow
    controller, service, network, session = setup
    editor = WelcomeEditWindow("S1", controller)
    qtbot.addWidget(editor)
    assert ("get_all_welcome_templates", "S1") in service.calls
    assert ("get_welcome_placeholders", "S1") in service.calls

    session.welcome_placeholder_model.contents = {"SystemName": "Black Ice", "Motto": "Jack in"}
    assert [editor.placeholder_table.item(r, 0).text() for r in range(2)] == ["{{Motto}}", "{{SystemName}}"]
    assert editor.placeholder_table.item(1, 1).text() == "Black Ice"

    session.welcome_template_model.contents = [
        SimpleNamespace(id="7", sequence=1, content_type=1, content="Welcome to {{ SystemName }}")]
    editor.welcome_selection_box.setCurrentIndex(1)
    assert editor.welcome_content_edit.toPlainText() == "Welcome to {{ SystemName }}"
    assert editor.welcome_content_preview.toPlainText() == "Welcome to Black Ice"

    editor.welcome_content_edit.moveCursor(QtGui.QTextCursor.MoveOperation.End)
    editor.insert_placeholder(0)
    assert editor.welcome_content_edit.toPlainText() == "Welcome to {{ SystemName }}{{Motto}}"
    assert editor.welcome_content_preview.toPlainText() == "Welcome to Black IceJack in"


def test_old_server_template_failure_falls_back_to_live_entries(setup):
    controller, service, network, session = setup
    network.deliver(response("GET_ALL_WELCOME_TEMPLATES", "unknown action", code="BAD_REQUEST"))
    assert service.calls == [("get_all_welcome_assets", "S1")]
    assert session.welcome_template_model.contents == []

    payload = encode(json.dumps([{"id": 3, "sequence": 1, "contentType": 2, "content": encode("<b>Hi</b>")}]))
    network.deliver(response("GET_ALL_WELCOME_ENTRIES", payload))
    assert [a.id for a in session.welcome_template_model.contents] == ["3"]
    assert [a.id for a in session.welcome_asset_model.contents] == ["3"]


def test_old_server_placeholder_failure_marks_unavailable(qtbot, setup):
    from view.custom_ui_components.admin.welcome_editor import WelcomeEditWindow
    controller, service, network, session = setup
    editor = WelcomeEditWindow("S1", controller)
    qtbot.addWidget(editor)
    assert "Loading" in editor.placeholder_status.text()

    network.deliver(response("GET_WELCOME_PLACEHOLDERS", "unknown action", code="BAD_REQUEST"))
    assert session.welcome_placeholder_model.loaded
    assert not session.welcome_placeholder_model.available
    assert "0.25.0" in editor.placeholder_status.text()
    assert editor.placeholder_table.rowCount() == 0

    network.deliver(response("GET_WELCOME_PLACEHOLDERS", encode(json.dumps({"SystemName": "Black Ice"}))))
    assert session.welcome_placeholder_model.available
    assert editor.placeholder_status.text() == ""
    assert editor.placeholder_table.rowCount() == 1


def _png_base64(width=3, height=2) -> str:
    import base64
    from PyQt6.QtCore import QBuffer, QByteArray, QIODevice
    from PyQt6.QtGui import QImage
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(0xff0000)
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return base64.b64encode(bytes(data)).decode()


def test_image_detection_and_insert_text(qapp):
    from utils.welcome_placeholders import image_mime_type, placeholder_insert_text, replace_image_sources
    png = _png_base64()
    assert image_mime_type(png) == "image/png"
    assert image_mime_type("/9j/4AAQSkZJRgABAQ") == "image/jpeg"
    assert image_mime_type("data:image/gif;base64,R0lGODlh") == "image/gif"
    assert image_mime_type("Electric Gypsy") is None
    assert image_mime_type("dGVzdGluZw==") is None  # base64 text, not an image

    assert placeholder_insert_text("OwnerAvatar", png, True) == \
        '<img src="data:image/png;base64,{{OwnerAvatar}}" alt="OwnerAvatar"/>'
    assert placeholder_insert_text("Logo", "data:image/gif;base64,R0lGODlh", True) == \
        '<img src="{{Logo}}" alt="Logo"/>'
    assert placeholder_insert_text("OwnerAvatar", png, False) == "{{OwnerAvatar}}"
    assert placeholder_insert_text("SystemName", "Black Ice", True) == "{{SystemName}}"

    html = '<img src="data:image/png;base64,{{ A }}"/> {{A}} <img src=\'{{B}}\'/>'
    assert replace_image_sources(html, {"A": "x:A"}) == '<img src="x:A"/> {{A}} <img src=\'{{B}}\'/>'


def test_editor_inserts_inline_image_for_html_and_previews_it(qtbot, setup):
    from view.custom_ui_components.admin.welcome_editor import WelcomeEditWindow
    controller, service, network, session = setup
    editor = WelcomeEditWindow("S1", controller)
    qtbot.addWidget(editor)
    png = _png_base64(50, 60)
    session.welcome_placeholder_model.contents = {"OwnerAvatar": png, "SystemName": "Black Ice"}
    assert editor.placeholder_table.item(0, 1).text().startswith("[PNG image,")

    editor.welcome_content_type_selection_box.setCurrentIndex(0)  # TextContent: plain token
    editor.insert_placeholder(0)
    assert editor.welcome_content_edit.toPlainText() == "{{OwnerAvatar}}"

    editor.welcome_content_edit.clear()
    editor.welcome_content_type_selection_box.setCurrentIndex(1)  # HTMLContent: inline image
    editor.insert_placeholder(0)
    editor.insert_placeholder(1)
    assert editor.welcome_content_edit.toPlainText() == \
        '<img src="data:image/png;base64,{{OwnerAvatar}}" alt="OwnerAvatar"/>{{SystemName}}'

    preview_html = editor.welcome_content_preview.toHtml()
    assert "subspace-placeholder:OwnerAvatar" in preview_html
    assert png not in preview_html
    assert "Black Ice" in editor.welcome_content_preview.toPlainText()
    from PyQt6.QtCore import QUrl
    from PyQt6.QtGui import QTextDocument
    image = editor.welcome_content_preview.loadResource(QTextDocument.ResourceType.ImageResource,
                                                        QUrl("subspace-placeholder:OwnerAvatar"))
    assert (image.width(), image.height()) == (50, 60)

    editor.welcome_content_edit.setPlainText('<img src="data:image/png;base64,{{OwnerAvatar}}"/>')
    editor.welcome_content_preview.document().setTextWidth(500)
    assert editor.welcome_content_preview.document().size().height() >= 60


def test_server_substituted_inline_image_renders_in_text_edit(qtbot):
    from PyQt6.QtWidgets import QTextEdit
    from utils.welcome_placeholders import substitute_placeholders
    png = _png_base64(60, 70)
    html = substitute_placeholders('<p>Hi</p><img src="data:image/png;base64,{{OwnerAvatar}}"/>', {"OwnerAvatar": png})
    view = QTextEdit()
    qtbot.addWidget(view)
    view.setText(html)
    plain = QTextEdit()
    qtbot.addWidget(plain)
    plain.setText("<p>Hi</p>")
    for widget in (view, plain):
        widget.document().setTextWidth(500)
    assert view.document().size().height() >= plain.document().size().height() + 50


def test_register_session_does_not_duplicate_listeners_on_same_network(setup):
    controller, service, network, session = setup
    count = len(network.listeners)
    controller.register_session(session)
    assert len(network.listeners) == count

    network.deliver(response("UPDATE_WELCOME_ENTRY", ""))
    assert service.calls == [("get_all_welcome_assets", "S1"), ("get_all_welcome_templates", "S1")]

    other = fake_session(FakeNetwork())
    controller.register_session(other)
    assert len(other.network.listeners) == count


def test_application_log_truncates_huge_lines():
    from view.custom_ui_components.main_control_bar import UiMainWindow
    text = "short\n" + "A" * 600_000 + "\nend"
    result = UiMainWindow.truncate_log_text(text)
    lines = result.split("\n")
    assert lines[0] == "short" and lines[2] == "end"
    assert lines[1].startswith("A" * UiMainWindow.MAX_LOG_LINE_CHARS + "... [598,000 more characters")
    assert UiMainWindow.truncate_log_text("ok\n") == "ok\n"
