import base64
import sqlite3

import pytest
from PyQt5 import QtCore, QtGui


NAMES = {"system_banner": "SystemBanner", "owner_avatar": "OwnerAvatar"}


@pytest.fixture
def legacy_property_groups():
    return False


@pytest.fixture
def live_database_seed(legacy_property_groups):
    def seed(database, users):
        image = QtGui.QImage(32, 16, QtGui.QImage.Format_RGB32)
        image.fill(QtGui.QColor("blue"))
        buffer = QtCore.QBuffer()
        assert buffer.open(QtCore.QIODevice.WriteOnly)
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
            if legacy_property_groups:
                connection.execute("UPDATE PropertyGroup SET id=id+80")
    return seed


def stored_images(cluster):
    with sqlite3.connect(cluster.directory / "subspace_db.sqlite") as connection:
        return {name: (id_, value) for id_, name, value in connection.execute(
            "SELECT id, name, value FROM Property WHERE name IN ('SystemBanner', 'OwnerAvatar')")}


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
