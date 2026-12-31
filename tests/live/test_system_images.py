# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import sqlite3

import pytest
from PyQt6 import QtCore, QtGui


NAMES = {"system_banner": "SystemBanner", "owner_avatar": "OwnerAvatar"}
LEGACY_HTML = ('<!doctype html><html><head><title>Legacy</title></head><body>'
               '<table width="600" align="center"><tbody><tr><td><h2 class="heading">Legacy heading</h2>'
               '<p>Keep this paragraph</p><img src="data:image/png;base64,{{SystemBanner}}" alt="Banner">'
               '</td></tr></tbody></table></body></html>')


@pytest.fixture
def legacy_property_groups():
    return False


@pytest.fixture
def live_database_seed(legacy_property_groups):
    def seed(database, users):
        image = QtGui.QImage(32, 16, QtGui.QImage.Format.Format_RGB32)
        image.fill(QtGui.QColor("blue"))
        buffer = QtCore.QBuffer()
        assert buffer.open(QtCore.QIODevice.OpenModeFlag.WriteOnly)
        assert image.save(buffer, "PNG")
        encoded = base64.b64encode(buffer.data()).decode("ascii")
        buffer.close()
        with sqlite3.connect(database) as connection:
            for name in NAMES.values():
                cursor = connection.execute("UPDATE Property SET value = ? WHERE name = ?", (encoded, name))
                assert cursor.rowcount == 1
            connection.execute("DELETE FROM Welcome")
            content = '<h1>Welcome</h1><img src="data:image/png;base64,{{SystemBanner}}"/><img src="data:image/png;base64,{{OwnerAvatar}}"/>'
            connection.execute("INSERT INTO Welcome(sequence,contentType,content) VALUES (1,2,?)",
                               (base64.b64encode(content.encode()).decode(),))
            connection.execute("INSERT INTO Welcome(sequence,contentType,content) VALUES (995,2,?)",
                               (base64.b64encode(LEGACY_HTML.encode()).decode(),))
            if legacy_property_groups:
                connection.execute("UPDATE PropertyGroup SET id=id+80")
    return seed


def stored_images(cluster):
    with sqlite3.connect(cluster.directory / "subspace_db.sqlite") as connection:
        return {name: (id_, value) for id_, name, value in connection.execute(
            "SELECT id, name, value FROM Property WHERE name IN ('SystemBanner', 'OwnerAvatar')")}


def test_welcome_editor_preserves_template_and_clients_render_placeholder(live_cluster):
    admin, observer, _ = live_cluster.clients
    system_name = "Template test system"
    admin.command("system_properties_save", fields={"system_name": system_name})
    assert "Welcome" in observer.command("welcome_rendered", contains="Welcome")

    created = admin.command("welcome_template_create", prefix="Greeting: ")
    assert created["raw"] == "Greeting: {{SystemName}}"
    assert created["preview"] == "Greeting: " + system_name
    assert created["preview"] in admin.command("welcome_rendered", contains=created["preview"])
    edited = admin.command("welcome_template_update", id=created["id"], previous=created["raw"],
                           prefix="Updated greeting: ")
    assert edited == {"id": created["id"], "raw": "Updated greeting: {{SystemName}}",
                      "preview": "Updated greeting: " + system_name}
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        sequence, content_type, content = connection.execute(
            "SELECT sequence, contentType, content FROM Welcome WHERE id=?", (created["id"],)).fetchone()
        assert (sequence, content_type, base64.b64decode(content).decode()) == (999, 1, edited["raw"])
    assert edited["preview"] in observer.command("welcome_rendered", contains=edited["preview"])

    admin.command("welcome_template_delete", id=created["id"])
    assert edited["preview"] not in admin.command("welcome_rendered", contains="Welcome", absent=edited["preview"])
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        assert connection.execute("SELECT id FROM Welcome WHERE id=?", (created["id"],)).fetchone() is None


def test_visual_welcome_html_stays_local_until_submit_and_opens_external_links(live_cluster):
    admin, observer, _ = live_cluster.clients
    image = live_cluster.directory / "designed.png"
    sample = QtGui.QImage(20, 15, QtGui.QImage.Format.Format_RGB32)
    sample.fill(QtGui.QColor("red"))
    assert sample.save(str(image), "PNG")
    raw = admin.command("welcome_template_design", image=str(image))
    assert "<!-- Existing content -->" in raw
    assert "{{SystemName}}" in raw
    assert "color: #123456" in raw
    assert "width:" in raw and "height:" in raw
    assert "<div" in raw and raw.index("External example") < raw.index("</div>")
    assert 'href="https://example.com/" target="_blank" rel="noopener">External example</a>' in raw
    assert "data:image/png;base64," in raw
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        assert not connection.execute("SELECT id FROM Welcome WHERE sequence=999").fetchall()
    assert "Designed Heading" not in observer.command("welcome_rendered", contains="Welcome")

    entry_id = admin.command("welcome_template_publish", raw=raw)
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        kind, saved = connection.execute("SELECT contentType, content FROM Welcome WHERE id=?", (entry_id,)).fetchone()
        assert kind == 2 and base64.b64decode(saved).decode() == raw
    text = observer.command("welcome_rendered", contains="Added in Source", inline_image=True,
                            link={"label": "External example", "url": "https://example.com/"})
    assert text.index("Designed Heading") < text.index("Greeting: ") < text.index("External example")


def test_visual_welcome_editor_edits_existing_nested_html(live_cluster):
    admin, observer, _ = live_cluster.clients
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        entry_id, = connection.execute("SELECT id FROM Welcome WHERE sequence=995").fetchone()
        raw = admin.command("welcome_template_edit_existing_design", id=str(entry_id))
        stored, = connection.execute("SELECT content FROM Welcome WHERE id=?", (entry_id,)).fetchone()
        assert base64.b64decode(stored).decode() == LEGACY_HTML

    assert raw.startswith('<!doctype html><html><head><title>Legacy</title></head><body>'
                          '<table width="600" align="center"><tbody><tr><td>')
    assert '<p>Keep this paragraph</p><img src="data:image/png;base64,{{SystemBanner}}" alt="Banner">' in raw
    assert raw.endswith("<ul><li>List item</li></ul>\n</td></tr></tbody></table></body></html>")
    assert 'class="heading"' in raw and 'style="width: 65%"' in raw
    assert admin.command("welcome_template_publish", raw=raw) == str(entry_id)
    assert "Keep this paragraph" in observer.command("welcome_rendered", contains="Revised legacy heading")


@pytest.mark.parametrize("legacy_property_groups", [False, True], ids=["seed-groups", "legacy-groups"])
def test_system_text_properties_save_and_refresh_every_field(live_cluster, legacy_property_groups):
    admin, peer, _ = live_cluster.clients
    fields = {
        "system_name": 'Live "system" name',
        "system_description": "Updated description\nSecond line",
        "system_info": "Paths: C:\\SubSpace\nOwner's information",
        "owner_name": "Updated Owner",
    }
    before = stored_images(live_cluster)
    result = admin.command("system_properties_save", fields=fields)
    assert result["status"] == "System properties saved.", result
    assert result["fields"] == fields
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        saved = dict(connection.execute(
            "SELECT name,value FROM Property WHERE name IN "
            "('SystemName','SystemDescription','SystemInfo','OwnerName')"))
    assert saved == dict(zip(("SystemName", "SystemDescription", "SystemInfo", "OwnerName"), fields.values()))
    assert stored_images(live_cluster) == before
    assert peer.command("system_images_read")["fields"] == fields
    unchanged = admin.command("system_properties_save", fields=fields)
    assert unchanged["status"] == "No changes to save.", unchanged


@pytest.mark.parametrize("images", [
    ["system_banner"], ["owner_avatar"], ["system_banner", "owner_avatar"],
])
def test_system_image_removal_persists_null_and_allows_replacement(live_cluster, images):
    cluster = live_cluster
    admin, peer, _ = cluster.clients
    before = stored_images(cluster)
    prepared = admin.command("system_images_prepare_remove", images=images)
    assert stored_images(cluster) == before
    for key, image in prepared["images"].items():
        assert image["remove_checked"] == (key in images)
        assert image["enabled"] == (key not in images)
        assert image["preview"] == before[NAMES[key]][1]
    result = admin.command("system_images_remove", images=images)
    assert result["status"] == "System properties saved.", result
    expected = {name: (id_, None if name in {NAMES[key] for key in images} else value)
                for name, (id_, value) in before.items()}
    assert stored_images(cluster) == expected
    for client in (admin, peer):
        refreshed = client.command("system_images_read")
        for key, image in refreshed["images"].items():
            assert (image["id"], image["value"]) == expected[NAMES[key]]
            assert not image["remove_checked"]
            if key in images:
                assert image["preview"] == ""
    replaced = admin.command("system_images_replace", images=images)
    assert replaced["status"] == "System properties saved.", replaced
    for key in images:
        image = replaced["images"][key]
        assert image["value"] == image["preview"] and image["value"]
        assert stored_images(cluster)[NAMES[key]] == (before[NAMES[key]][0], image["value"])
    refreshed = peer.command("system_images_read")
    for key, image in refreshed["images"].items():
        assert (image["id"], image["value"]) == stored_images(cluster)[NAMES[key]]
        assert image["preview"] == image["value"]
        assert not image["remove_checked"]


def test_large_image_submission_and_automatic_welcome_refresh_remain_responsive(live_cluster):
    admin = live_cluster.clients[0]
    result = admin.command("system_images_replace", images=["system_banner", "owner_avatar"],
                           dimensions=[2048, 2048], noise=True)
    assert result["status"] == "System properties saved."
    assert result["heartbeat_gap"] < 1.0, (
        f"UI event loop blocked for {result['heartbeat_gap']:.2f}s\n"
        + "\n".join(dict.fromkeys(result["stalled_stacks"])))
    for image in result["images"].values():
        assert len(image["value"]) > 10_000_000
        assert image["preview"] == image["value"]
    # The refreshed Welcome entries inline every large image (~160 MB); each client must still read the
    # frame and stay connected, then answer a later round trip.
    for client in live_cluster.clients:
        refreshed = client.command("system_images_read")
        assert {name: image["value"] for name, image in refreshed["images"].items()} == {
            name: image["value"] for name, image in result["images"].items()}
        assert client.command("connection_state")["connected"] is True
