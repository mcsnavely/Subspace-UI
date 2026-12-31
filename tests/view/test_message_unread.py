# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from types import SimpleNamespace
from unittest.mock import Mock

from PyQt6.QtCore import Qt

from controller.services.session.session_factory import SessionFactory
from model.messages_model import MessagesModel
from model.topics_model import TopicsModel
from view.custom_ui_components.remote_client.views.messaging_view import MessagingView


def make_view(qtbot, monkeypatch):
    session = Mock()
    session.user_id = "8"
    session.users_model.contents = []
    session.topics_model = TopicsModel()
    session.messages_model = MessagesModel()
    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _: session)
    controller = Mock()
    view = MessagingView("session-1", Mock(), controller)
    qtbot.addWidget(view)
    session.topics_model.contents = [
        SimpleNamespace(id="42", name="General"), SimpleNamespace(id="43", name="Other")]
    view.topics_list.setCurrentRow(0)
    session.messages_model.contents = [
        {"id": 101, "title": "First", "body": "First body", "authorUserId": "8",
         "thread": {"id": 7, "name": "A thread"}},
        {"id": 102, "title": "Second", "body": "Second body", "authorUserId": "8",
         "thread": {"id": 7, "name": "A thread"}},
        {"id": 103, "title": "Third", "body": "Third body", "authorUserId": "8",
         "thread": {"id": 8, "name": "B thread"}},
    ]
    session.messages_model.unread_by_topic = {"42": [101, 102, 103], "43": [104]}
    return view, session, controller


def test_bold_aggregates_clear_only_after_last_child_read_without_rebuilding(qtbot, monkeypatch):
    view, session, controller = make_view(qtbot, monkeypatch)
    assert all(view.topics_list.item(index).font().bold() for index in range(2))
    assert all(view.threads_tree.topLevelItem(index).font(0).bold() for index in range(2))
    assert all(view.messages_list.item(index).font().bold() for index in range(2))
    selected = view.messages_list.currentItem()
    session.messages_model.unread_by_topic = {"42": [102, 103], "43": [104]}
    assert selected is view.messages_list.currentItem()
    assert not selected.font().bold()
    assert view.threads_tree.topLevelItem(0).font(0).bold()
    assert view.topics_list.item(0).font().bold()
    session.messages_model.unread_by_topic = {"42": [103], "43": [104]}
    assert not view.threads_tree.topLevelItem(0).font(0).bold()
    assert view.threads_tree.topLevelItem(1).font(0).bold()
    assert view.topics_list.item(0).font().bold()
    session.messages_model.unread_by_topic = {"43": [104]}
    assert not view.topics_list.item(0).font().bold()
    assert view.topics_list.item(1).font().bold()
    controller.mark_message_read.assert_not_called()


def test_only_visible_selected_message_is_acknowledged_and_stays_bold_until_confirmed(qtbot, monkeypatch):
    view, session, controller = make_view(qtbot, monkeypatch)
    controller.mark_message_read.assert_not_called()
    view.show()
    qtbot.waitUntil(lambda: controller.mark_message_read.called)
    controller.mark_message_read.assert_called_with("session-1", "101")
    assert view.messages_list.item(0).font().bold()
    view.messages_list.setCurrentRow(1)
    controller.mark_message_read.assert_called_with("session-1", "102")
    view.read_tracking_failed("session-1", "Permission denied")
    assert "Permission denied" in view.read_status_label.text()
    assert view.messages_list.item(1).font().bold()
    view.hide()
    controller.mark_message_read.reset_mock()
    view.messages_list.setCurrentRow(0)
    session.messages_model.unread_by_topic = {"42": [101, 102]}
    controller.mark_message_read.assert_not_called()


def test_switching_threads_renders_unread_fonts(qtbot, monkeypatch):
    view, session, controller = make_view(qtbot, monkeypatch)
    view.threads_tree.setCurrentItem(view.threads_tree.topLevelItem(1))
    assert view.messages_list.count() == 1
    assert view.messages_list.item(0).data(Qt.ItemDataRole.UserRole)["id"] == 103
    assert view.messages_list.item(0).font().bold()
    session.messages_model.unread_by_topic = {}
    assert not view.messages_list.item(0).font().bold()
