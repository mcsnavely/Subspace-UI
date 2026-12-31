# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json
import sqlite3
from datetime import datetime

import pytest
from PyQt6.QtCore import QSettings
from PyQt6.QtGui import QImage


@pytest.fixture
def live_database_seed():
    def seed(database, users):
        with sqlite3.connect(database) as connection:
            def set_property(property_id, data):
                connection.execute("UPDATE Property SET value = ? WHERE id = ?",
                                   (base64.b64encode(json.dumps(data).encode()).decode(), property_id))

            for index, role_name in enumerate(("NormalUsersRole", "TrialUsersRole"), 1):
                role_id, raw = connection.execute(
                    "SELECT id, value FROM Property WHERE name = ?", (role_name,)).fetchone()
                role = json.loads(base64.b64decode(raw))
                role.update(connectRemotely=True, postToFeed=index == 1)
                set_property(role_id, role)
                user_id = users[index]["user_id"]
                raw, = connection.execute("SELECT value FROM Property WHERE id = ?", (user_id,)).fetchone()
                user = json.loads(base64.b64decode(raw))
                user["assignedRoleIds"] = [str(role_id)]
                set_property(user_id, user)
            connection.executemany("INSERT INTO Welcome (sequence, contentType, content) VALUES (?, 2, ?)",
                                   [(800, "<p>Before feed</p>"), (802, "<p>After feed</p>")])

    return seed


def test_welcome_feed_cards_comments_and_images(live_cluster):
    admin, poster, reader = live_cluster.clients
    authors = [user["user_name"] for user in live_cluster.users[:2]]
    title = "Live feed card"
    edited = "Updated feed card"
    image = live_cluster.directory / "feed.png"
    sample = QImage(20, 20, QImage.Format.Format_RGB32)
    sample.fill(0xFF335577)
    assert sample.save(str(image), "PNG")

    feed_id = admin.command("welcome_feed_create", title=title, image=str(image))
    posted = poster.command("welcome_feed_post", title=title, image=str(image))
    read = reader.command("welcome_feed_read", title=title)
    assert read["created_at"] == posted["created_at"]
    assert read["comment_dates"] == posted["comment_dates"]
    assert read["visible_images"] == posted["visible_images"]
    assert "Edited comment with an image" in read["text"]
    card_byline = read["text"].index(f"{authors[0]} ·")
    comment_byline = read["text"].index(f"{authors[1]} ·")
    assert read["text"].index(title) < card_byline < read["text"].index("Card body")
    assert read["text"].index("Comments") < comment_byline < read["text"].index("Edited comment with an image")
    assert "\U0001f44e 1" in read["text"]
    assert posted["comment_reactions"] == [(0, 1, "DISLIKE")]
    assert read["comment_reactions"] == [(0, 1, "NONE")]
    assert read["color"] == "#111111"
    assert read["visible_images"] == 2
    assert datetime.fromisoformat(read["created_at"]).utcoffset() is not None
    assert len(read["comment_dates"]) == 1
    assert datetime.fromisoformat(read["comment_dates"][0]).utcoffset() is not None

    result = admin.command("welcome_feed_edit", title=title, new_title=edited, authors=authors)
    assert result["created_at"] == read["created_at"]
    assert result["color"] == "#ffffff"
    assert result["card_reactions"] == (0, 1, "NONE")
    assert result["comment_reactions"] == [(1, 1, "LIKE")]
    read = reader.command("welcome_feed_read", title=edited)
    assert read["comment_reactions"] == [(1, 1, "NONE")]
    assert "\U0001f44d 1" in read["text"]
    assert all(f"{author} ·" in read["text"] for author in authors)
    settings = QSettings(str(admin.directory / "settings/SubSpace/SubSpace-UI.ini"), QSettings.Format.IniFormat)
    assert settings.value("WelcomeFeed/RecentCardColors", type=list) == [
        "#ffffff", "#111111", "#012255", *(f"#{index:02x}2255" for index in range(10, 3, -1))
    ]
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        assert connection.execute("SELECT title, color FROM FeedCard").fetchall() == [(edited, "#ffffff")]
        assert connection.execute("SELECT body FROM FeedComment").fetchall() == [("Edited comment with an image",)]
        assert connection.execute("SELECT reactions FROM FeedComment_reactions ORDER BY reactions").fetchall() == [
            ("DISLIKE",), ("LIKE",)]
        assert connection.execute("SELECT authorId FROM FeedCard").fetchone() == (live_cluster.users[0]["user_id"],)
        assert connection.execute("SELECT authorId FROM FeedComment").fetchone() == (live_cluster.users[1]["user_id"],)
        connection.execute("UPDATE FeedCard SET authorId = NULL")
        connection.execute("UPDATE FeedComment SET authorId = NULL")
    legacy = reader.command("welcome_feed_read", title=edited)
    assert legacy["text"].count("Unknown author ·") == 2
    admin.command("welcome_feed_moderate", title=edited)
    admin.command("welcome_feed_delete_card", title=edited)
    admin.command("welcome_feed_remove", id=feed_id)
    reader.command("welcome_feed_absent")
    with sqlite3.connect(live_cluster.directory / "subspace_db.sqlite") as connection:
        assert connection.execute("SELECT COUNT(*) FROM FeedCard").fetchone() == (0,)
        assert connection.execute("SELECT COUNT(*) FROM FeedComment").fetchone() == (0,)
        assert connection.execute("SELECT COUNT(*) FROM FeedComment_reactions").fetchone() == (0,)
