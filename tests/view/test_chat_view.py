# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json
import pytest

from PyQt6 import QtCore, QtGui
from PyQt6.QtCore import Qt
from unittest.mock import Mock
from PyQt6 import QtWidgets
from utils.color_scheme import apply_color_scheme, status_color
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.services.session.session_factory import SessionFactory
from tests.base_server_test_with_ui import BaseServerTestWithUi
from tests.test_color_scheme import BUNDLED_SCHEMES, contrast_ratio
from view.custom_ui_components.remote_client.views.chat_view import ChatView


class TestChatView(BaseServerTestWithUi):
    @pytest.fixture(autouse=True)
    def chat_settings(self, tmp_path, monkeypatch):
        settings = QtCore.QSettings(str(tmp_path / "chat.ini"), QtCore.QSettings.Format.IniFormat)
        monkeypatch.setattr(
            "view.custom_ui_components.remote_client.views.chat_view.QSettings", lambda *_: settings)
        return settings

    @pytest.fixture
    def chat_theme(self, qapp):
        palette = QtGui.QPalette(qapp.palette())
        style = qapp.style().objectName()
        stylesheet = qapp.styleSheet()
        status_colors = qapp.property("statusColors")
        yield qapp
        qapp.setStyle(style)
        qapp.setPalette(palette)
        qapp.setStyleSheet(stylesheet)
        qapp.setProperty("statusColors", status_colors)

    def test_push_reads_only_visible_room_and_never_polls(self, qtbot, context, monkeypatch):
        session = context.get_local_session()
        controller = context.get_controller("chat_controller")
        for action in ("refresh_rooms", "get_room_messages", "get_room_members"):
            monkeypatch.setattr(controller, action, Mock())
        mark_read = Mock()
        polls = Mock()
        monkeypatch.setattr(controller, "mark_room_read", mark_read)
        monkeypatch.setattr(controller, "get_messages", polls)
        session.chat_model.push_enabled = True
        session.chat_model.joined_rooms = [{"id": 1, "roomName": "live"}]
        view = ChatView(session.id, context.get_controller("client_controller"), controller)
        qtbot.addWidget(view)
        view.show()
        view.chat_model_changed()
        view.select_room("1")
        first = {"id": 1, "roomId": 1, "fromUserId": 8, "message": "first", "createdAtEpochMs": 1}
        second = {**first, "id": 2, "message": "second", "createdAtEpochMs": 2}
        session.chat_model.append_messages_for_room("1", [first])
        view.chat_action_completed(session.id, "GET_ROOM_MESSAGES_WITH_READ_POSITION", "1", "OK", "")
        qtbot.waitUntil(lambda: mark_read.call_count == 1)
        mark_read.assert_called_with(session.id, "1", 1)
        view.chat_action_completed(session.id, "MARK_ROOM_READ", "1", "OK", "")
        view.hide()
        session.chat_model.append_messages_for_room("1", [second])
        qtbot.wait(350)
        assert mark_read.call_count == 1
        view.show()
        qtbot.waitUntil(lambda: mark_read.call_count == 2)
        mark_read.assert_called_with(session.id, "1", 2)
        view.chat_action_completed(session.id, "MARK_ROOM_READ", "1", "OK", "")
        session.chat_model.append_messages_for_room("1", [second])
        qtbot.wait(350)
        assert mark_read.call_count == 2
        view.poll_active_room()
        polls.assert_not_called()

    def test_same_name_rooms_show_owners_and_keep_operations_isolated(self, qtbot, context, monkeypatch):
        session = context.get_local_session()
        controller = context.get_controller("chat_controller")
        for action in ("refresh_rooms", "get_room_messages", "get_room_members", "start_room", "send_message"):
            monkeypatch.setattr(controller, action, Mock())
        own_room = {"id": 4, "roomName": "testing", "createdByUserId": 8, "ownerName": "Me"}
        other_room = {"id": 1, "roomName": "testing", "createdByUserId": 12, "ownerName": "Other"}
        session.chat_model.created_rooms = [own_room]
        session.chat_model.joined_rooms = [own_room, other_room]
        session.chat_model.set_messages_for_room("4", [{"id": 1, "message": "mine"}])
        session.chat_model.set_messages_for_room("1", [{"id": 2, "message": "theirs"}])
        view = ChatView(session.id, context.get_controller("client_controller"), controller)
        qtbot.addWidget(view)
        view.chat_model_changed()
        assert view.rooms_list.count() == 2
        assert "Other" in view.rooms_list.item(0).text()
        assert "Me" in view.rooms_list.item(1).text()
        view.select_room("1")
        assert not view.delete_room_button.isEnabled()
        assert view.send_button.isEnabled()
        assert "theirs" in view.messages_list.item(0).text()
        view.message_input.setText("only to the other owner's room")
        view.send_message()
        controller.send_message.assert_called_once_with(
            session.id, "1", "only to the other owner's room")
        view.select_room("4")
        assert view.delete_room_button.isEnabled()
        assert "mine" in view.messages_list.item(0).text()

    def test_room_deletion_clears_active_room_but_preserves_other_selection(self, qtbot, context, monkeypatch):
        session = context.get_local_session()
        controller = context.get_controller("chat_controller")
        for action in ("refresh_rooms", "get_room_messages", "get_room_members"):
            monkeypatch.setattr(controller, action, Mock())
        session.chat_model.joined_rooms = [
            {"id": 1, "roomName": "removed"}, {"id": 2, "roomName": "kept"}]
        session.chat_model.set_messages_for_room("1", [{"id": 1, "message": "old"}])
        view = ChatView(session.id, context.get_controller("client_controller"), controller)
        qtbot.addWidget(view)
        view.chat_model_changed()
        view.select_room("2")
        controller.room_deleted.emit(session.id, "1")
        assert view.active_room_label.text() == "kept"
        view.select_room("1")
        view.message_input.setText("unfinished")
        session.chat_model.remove_room("1")
        controller.room_deleted.emit(session.id, "1")
        qtbot.waitUntil(lambda: view.rooms_list.count() == 1)
        assert view.active_room_label.text() == "Select a chat room"
        assert view.status_label.text() == "This chat room was deleted."
        assert view.messages_list.count() == view.members_list.count() == 0
        assert not view.message_input.text()
        assert not view.send_button.isEnabled()

    def test_super_admin_can_join_selected_read_only_room_without_an_invitation(
            self, qtbot, context, monkeypatch):
        session = context.get_local_session()
        controller = context.get_controller("chat_controller")
        for action in ("refresh_rooms", "get_room_messages", "get_room_members"):
            monkeypatch.setattr(controller, action, Mock())
        join = Mock()
        monkeypatch.setattr(controller, "join_room", join)
        dialog = Mock()
        monkeypatch.setattr(QtWidgets.QInputDialog, "getText", dialog)
        session.chat_model.is_administrator = True
        session.chat_model.administrator_rooms = [
            {"id": 27, "roomName": "All room", "createdByUserId": 12, "ownerName": "Owner"}]

        view = ChatView(session.id, context.get_controller("client_controller"), controller)
        qtbot.addWidget(view)
        view.show()
        view.chat_model_changed()

        assert view.rooms_list.count() == 1
        item = view.rooms_list.item(0)
        assert item.administrator_access
        assert "Super administrator access" in item.toolTip()
        view.select_room("27")
        controller.get_room_messages.assert_called_with(session.id, "27")
        controller.get_room_members.assert_called_with(session.id, "27")
        assert not view.send_button.isEnabled()
        assert not view.message_input.isEnabled()

        join.side_effect = OSError("Connection lost")
        qtbot.mouseClick(view.join_room_button, Qt.MouseButton.LeftButton)
        assert view.status_label.text() == "Connection lost"
        assert not view.send_button.isEnabled()
        join.side_effect = None
        join.reset_mock()

        qtbot.mouseClick(view.join_room_button, Qt.MouseButton.LeftButton)
        join.assert_called_once_with(session.id, "27")
        dialog.assert_not_called()
        assert not view.send_button.isEnabled()
        view.chat_action_completed(session.id, "JOIN_ROOM", "27", "BAD_REQUEST", "Join refused")
        assert view.status_label.text() == "Join refused"
        assert not view.send_button.isEnabled()
        view.chat_action_completed(session.id, "JOIN_ROOM", "27", "OK", "")
        session.chat_model.joined_rooms = session.chat_model.administrator_rooms
        view.chat_model_changed()
        assert view.send_button.isEnabled()
        assert view.message_input.isEnabled()

    @pytest.mark.parametrize("joined", [False, True])
    def test_super_admin_can_delete_another_owners_room_with_confirmation(
            self, qtbot, context, monkeypatch, joined):
        session = context.get_local_session()
        controller = context.get_controller("chat_controller")
        for action in ("refresh_rooms", "get_room_messages", "get_room_members", "delete_room"):
            monkeypatch.setattr(controller, action, Mock())
        question = Mock(return_value=QtWidgets.QMessageBox.StandardButton.No)
        monkeypatch.setattr(QtWidgets.QMessageBox, "question", question)
        session.chat_model.is_administrator = True
        room = {"id": 27, "roomName": "Another owner's room", "createdByUserId": 12}
        session.chat_model.administrator_rooms = [room]
        if joined:
            session.chat_model.joined_rooms = [room]
        view = ChatView(session.id, context.get_controller("client_controller"), controller)
        qtbot.addWidget(view)
        view.chat_model_changed()
        assert not view.delete_room_button.isEnabled()
        view.select_room("27")
        assert view.delete_room_button.isEnabled()

        qtbot.mouseClick(view.delete_room_button, Qt.MouseButton.LeftButton)
        question.assert_called_once()
        assert "all of its messages" in question.call_args.args[2]
        controller.delete_room.assert_not_called()

        question.return_value = QtWidgets.QMessageBox.StandardButton.Yes
        controller.delete_room.side_effect = OSError("Connection lost")
        qtbot.mouseClick(view.delete_room_button, Qt.MouseButton.LeftButton)
        assert view.status_label.text() == "Connection lost"
        assert view.delete_room_button.isEnabled()

        controller.delete_room.side_effect = None
        controller.delete_room.reset_mock()
        qtbot.mouseClick(view.delete_room_button, Qt.MouseButton.LeftButton)
        controller.delete_room.assert_called_once_with(session.id, "27")
        view.chat_action_completed(session.id, "DELETE_ROOM", "27", "NOT_AUTHORIZED", "Delete refused")
        assert view.status_label.text() == "Delete refused"
        assert view.delete_room_button.isEnabled()
        view.chat_action_completed(session.id, "DELETE_ROOM", "27", "OK", "")
        assert not view.delete_room_button.isEnabled()
        assert not view.send_button.isEnabled()
        assert view.messages_list.count() == 0

    @pytest.mark.parametrize("case", ["ordinary-user", "no-selection", "already-joined"])
    def test_join_room_keeps_id_dialog_when_selected_admin_shortcut_does_not_apply(
            self, qtbot, context, monkeypatch, case):
        session = context.get_local_session()
        controller = context.get_controller("chat_controller")
        for action in ("refresh_rooms", "get_room_messages", "get_room_members", "join_room"):
            monkeypatch.setattr(controller, action, Mock())
        dialog = Mock(return_value=(" 31 ", True))
        monkeypatch.setattr(QtWidgets.QInputDialog, "getText", dialog)
        session.chat_model.is_administrator = case != "ordinary-user"
        room = {"id": 27, "roomName": "All room", "createdByUserId": 12}
        session.chat_model.administrator_rooms = [room]
        if case == "already-joined":
            session.chat_model.joined_rooms = [room]
        view = ChatView(session.id, context.get_controller("client_controller"), controller)
        qtbot.addWidget(view)
        view.chat_model_changed()
        if case != "no-selection":
            view.select_room("27")

        view.join_room()

        dialog.assert_called_once()
        controller.join_room.assert_called_once_with(session.id, "31")

    def test_can_create_name_already_joined_under_another_owner(self, qtbot, context, monkeypatch):
        session = context.get_local_session()
        controller = context.get_controller("chat_controller")
        monkeypatch.setattr(controller, "refresh_rooms", Mock())
        monkeypatch.setattr(controller, "start_room", Mock())
        monkeypatch.setattr(QtWidgets.QInputDialog, "getText", Mock(return_value=("testing", True)))
        session.chat_model.joined_rooms = [{"id": 1, "roomName": "testing", "createdByUserId": 12}]
        view = ChatView(session.id, context.get_controller("client_controller"), controller)
        qtbot.addWidget(view)
        view.create_room()
        controller.start_room.assert_called_once_with(session.id, "testing")
        session.chat_model.created_rooms = [{"id": 4, "roomName": "testing", "createdByUserId": 8}]
        controller.start_room.reset_mock()
        view.create_room()
        controller.start_room.assert_not_called()
        assert "already own" in view.status_label.text()

    def test_compact_lists_above_full_width_messages_and_composer(self, qtbot, context, monkeypatch):
        controller = context.get_controller("chat_controller")
        monkeypatch.setattr(controller, "refresh_rooms", Mock())
        view = ChatView(context.get_local_session().id, context.get_controller("client_controller"), controller)
        qtbot.addWidget(view)
        view.resize(700, 550)
        view.show()
        qtbot.waitExposed(view)
        room_labels = [label for label in view.findChildren(QtWidgets.QLabel)
                       if label.text() == "Rooms"]
        assert len(room_labels) == 1
        room_actions = view.layout().itemAt(0).layout()
        assert all(isinstance(room_actions.itemAt(index).widget(), QtWidgets.QPushButton)
                   for index in range(room_actions.count()))
        rooms, members, messages = view.rooms_list, view.members_list, view.messages_list
        assert rooms.height() == members.height() == 100
        assert rooms.y() == members.y()
        assert rooms.geometry().right() < members.x()
        assert messages.y() > max(rooms.geometry().bottom(), members.geometry().bottom())
        assert messages.width() > rooms.width() + members.width()
        assert view.message_input.y() > messages.geometry().bottom()
        assert not view.send_button.isVisible()
        view.send_button.setEnabled(True)
        QtWidgets.QApplication.processEvents()
        assert view.send_button.y() >= messages.geometry().bottom()
        for i in range(30):
            rooms.addItem("Room {}".format(i))
            members.addItem("Member {}".format(i))
        qtbot.waitUntil(lambda: rooms.verticalScrollBar().maximum() > 0)
        assert members.verticalScrollBar().maximum() > 0

    def test_failed_create_then_send_uses_current_room_over_network(
            self, qtbot, server_good_logon, widget, main_window, context, monkeypatch):
        rooms = json.dumps([{"id": 4, "roomName": "test"}])

        def reply(action, code="OK", payload="{}", after=0):
            matcher = MessageMatcherBuilder(False).having("targetAction", action).build()
            qtbot.waitUntil(lambda: len(server_good_logon.get_received_messages(matcher)) > after)
            request = json.loads(server_good_logon.get_received_messages(matcher)[-1])
            server_good_logon.send_to_client(self.create_response_message(
                request_id=request["requestId"], target_action=action, response_code=code, payload=payload))

        self.connect_and_login(qtbot, main_window, widget, context)
        session = context.get_local_session()
        view = ChatView(session.id, context.get_controller("client_controller"),
                        context.get_controller("chat_controller"))
        qtbot.addWidget(view)
        view.show()
        reply("GET_CREATED_ROOMS", payload=rooms)
        reply("GET_JOINED_ROOMS", payload=rooms)
        qtbot.waitUntil(lambda: view.rooms_list.count() == 1)
        qtbot.waitUntil(lambda: bool(session.chat_model.joined_rooms))
        view.chat_model_changed()
        view.select_room("4")
        with qtbot.waitSignal(context.get_controller("chat_controller").action_completed,
                             check_params_cb=lambda _session, action, *_: action == "GET_ROOM_MESSAGES_WITH_READ_POSITION"):
            reply("GET_ROOM_MESSAGES_WITH_READ_POSITION", payload='{"messages":[]}')
        monkeypatch.setattr(QtWidgets.QInputDialog, "getText", Mock(return_value=("testing", True)))
        view.create_room()
        with qtbot.waitSignal(context.get_controller("chat_controller").action_completed,
                             check_params_cb=lambda _session, action, *_: action == "START_ROOM"):
            reply("START_ROOM", "BAD_REQUEST")
        assert "you may already own a room" in view.status_label.text()
        view.message_input.setText("A message after rejected creation  ")
        view.send_message()
        reply("SEND_MESSAGE")
        reply("GET_ROOM_MESSAGES_WITH_READ_POSITION", payload='{"messages":[]}', after=1)
        qtbot.waitUntil(lambda: view.message_input.text() == "")
        qtbot.wait(50)
        assert view.active_room_label.text() == "test"
        assert view.send_button.isEnabled()
        requests = [json.loads(message) for message in server_good_logon.get_received_messages()]
        chat_requests = [json.loads(base64.b64decode(request["payload"]))
                         for request in requests if request["targetKey"] == "ChatComponent"
                         and request["targetAction"] in {
                             "SEND_MESSAGE", "GET_ROOM_MESSAGES_WITH_READ_POSITION", "GET_ROOM_MEMBERS"}]
        assert chat_requests
        assert all(request["roomId"] == 4 for request in chat_requests)
        assert any(request.get("message") == "A message after rejected creation"
                   for request in chat_requests)

    def test_rejected_room_creation_never_switches_to_unjoined_room(self, qtbot, context, monkeypatch):
        session = context.get_local_session()
        controller = context.get_controller("chat_controller")
        monkeypatch.setattr(controller, "refresh_rooms", Mock())
        messages = Mock()
        members = Mock()
        monkeypatch.setattr(controller, "get_room_messages", messages)
        monkeypatch.setattr(controller, "get_room_members", members)
        start = Mock()
        monkeypatch.setattr(controller, "start_room", start)
        monkeypatch.setattr(QtWidgets.QInputDialog, "getText", Mock(return_value=("testing", True)))
        session.chat_model.created_rooms = [{"id": 4, "roomName": "test"}]
        session.chat_model.joined_rooms = [{"id": 4, "roomName": "test"}]
        view = ChatView(session.id, context.get_controller("client_controller"), controller)
        qtbot.addWidget(view)
        view.chat_model_changed()
        view.select_room("4")
        view.create_room()
        start.assert_called_once_with(session.id, "testing")
        view.chat_action_completed(session.id, "START_ROOM", "testing", "BAD_REQUEST", "BAD_REQUEST")
        assert "you may already own a room" in view.status_label.text()
        session.chat_model.set_messages_for_room("4", [
            {"id": 1, "message": "sent", "fromUserId": session.user_id, "createdAtEpochMs": 1234}])
        view.chat_model_changed()
        assert view.active_room_label.text() == "test"
        assert view.send_button.isEnabled()
        assert all(call.args[1] == "4" for call in messages.call_args_list)
        assert all(call.args[1] == "4" for call in members.call_args_list)
        send = Mock()
        monkeypatch.setattr(controller, "send_message", send)
        view.message_input.setText("next message")
        view.send_message()
        send.assert_called_once_with(session.id, "4", "next message")

    def test_new_room_selection_waits_until_confirmed_room_is_listed(self, qtbot, context, monkeypatch):
        session = context.get_local_session()
        controller = context.get_controller("chat_controller")
        for action in ("refresh_rooms", "get_room_messages", "get_room_members", "start_room"):
            monkeypatch.setattr(controller, action, Mock())
        monkeypatch.setattr(QtWidgets.QInputDialog, "getText", Mock(return_value=("new room", True)))
        view = ChatView(session.id, context.get_controller("client_controller"), controller)
        qtbot.addWidget(view)
        view.create_room()
        view.chat_action_completed(session.id, "START_ROOM", "2", "OK", "")
        view.chat_model_changed()
        assert view.active_room_label.text() == "Select a chat room"
        session.chat_model.created_rooms = [{"id": 2, "roomName": "new room"}]
        session.chat_model.joined_rooms = [{"id": 2, "roomName": "new room"}]
        view.chat_model_changed()
        assert view.active_room_label.text() == "new room"
        assert view.send_button.isEnabled()

    def test_selected_room_messages_render_at_the_bottom(self, qtbot, context, monkeypatch):
        session = context.get_local_session()
        chat_controller = context.get_controller("chat_controller")
        monkeypatch.setattr(chat_controller, "refresh_rooms", lambda *_: None)
        monkeypatch.setattr(chat_controller, "get_room_messages", lambda *_: None)
        monkeypatch.setattr(chat_controller, "get_room_members", lambda *_: None)

        session.chat_model.created_rooms = [{"id": 1, "roomName": "lobby"}]
        session.chat_model.joined_rooms = [{"id": 1, "roomName": "lobby"}]
        view = ChatView(session.id, context.get_controller("client_controller"), chat_controller)
        qtbot.addWidget(view)
        view.resize(900, 600)
        view.show()
        view.chat_model_changed()
        view.select_room("1")

        session.chat_model.set_messages_for_room("1", [
            {
                "id": message_id,
                "roomId": 1,
                "fromUserId": 8,
                "message": "message {0}".format(message_id),
                "createdAtEpochMs": message_id,
            }
            for message_id in range(1, 51)
        ])

        qtbot.waitUntil(lambda: view.messages_list.count() == 50)
        scrollbar = view.messages_list.verticalScrollBar()
        assert scrollbar.maximum() > 0
        assert scrollbar.value() == scrollbar.maximum()
        assert view.active_room_label.text() == "lobby"
        assert view.send_button.isEnabled()
        assert view.leave_room_button.isEnabled()

    def test_selected_room_restores_read_message_and_marks_only_the_visible_message(
            self, qtbot, context, monkeypatch):
        session = context.get_local_session()
        chat_controller = context.get_controller("chat_controller")
        for action in ("refresh_rooms", "get_room_messages", "get_room_members"):
            monkeypatch.setattr(chat_controller, action, Mock())
        mark_read = Mock()
        monkeypatch.setattr(chat_controller, "mark_room_read", mark_read)

        session.chat_model.joined_rooms = [{"id": 1, "roomName": "lobby"}]
        session.chat_model.set_last_read_message_id_for_room("1", 25)
        session.chat_model.set_messages_for_room("1", [
            {"id": message_id, "roomId": 1, "fromUserId": 8,
             "message": "message {}".format(message_id), "createdAtEpochMs": message_id}
            for message_id in range(1, 51)])
        view = ChatView(session.id, context.get_controller("client_controller"), chat_controller)
        qtbot.addWidget(view)
        view.resize(700, 450)
        view.show()
        view.select_room("1")
        view.chat_action_completed(session.id, "GET_ROOM_MESSAGES_WITH_READ_POSITION", "1", "OK", "")

        def visible_bottom_message_id():
            item = view.messages_list.itemAt(
                5, max(0, view.messages_list.viewport().height() - 2))
            return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

        qtbot.waitUntil(lambda: visible_bottom_message_id() == "25")
        view.messages_list.scrollToBottom()
        view.mark_displayed_messages_read()
        mark_read.assert_called_once_with(session.id, "1", 50)

    def test_viewport_resize_keeps_the_restored_bottom_message_anchored(self, qtbot, context, monkeypatch):
        session = context.get_local_session()
        chat_controller = context.get_controller("chat_controller")
        for action in ("refresh_rooms", "get_room_messages", "get_room_members", "mark_room_read"):
            monkeypatch.setattr(chat_controller, action, Mock())
        session.chat_model.joined_rooms = [{"id": 1, "roomName": "lobby"}, {"id": 2, "roomName": "other"}]
        for room_id, last_read in (("1", 25), ("2", 50)):
            session.chat_model.set_last_read_message_id_for_room(room_id, last_read)
            session.chat_model.set_messages_for_room(room_id, [
                {"id": message_id, "roomId": int(room_id), "fromUserId": 8,
                 "message": "message {}".format(message_id), "createdAtEpochMs": message_id}
                for message_id in range(1, 51)])
        view = ChatView(session.id, context.get_controller("client_controller"), chat_controller)
        qtbot.addWidget(view)
        view.resize(700, 450)
        view.show()

        def bottom_id():
            item = view.messages_list.itemAt(5, max(0, view.messages_list.viewport().height() - 2))
            return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

        view.select_room("1")
        view.chat_action_completed(session.id, "GET_ROOM_MESSAGES_WITH_READ_POSITION", "1", "OK", "")
        qtbot.waitUntil(lambda: bottom_id() == "25")
        view.resize(700, 300)
        qtbot.wait(20)
        qtbot.waitUntil(lambda: bottom_id() == "25")

        view.select_room("2")
        view.chat_action_completed(session.id, "GET_ROOM_MESSAGES_WITH_READ_POSITION", "2", "OK", "")
        qtbot.waitUntil(lambda: bottom_id() == "50")
        view.resize(700, 500)
        qtbot.wait(20)
        qtbot.waitUntil(lambda: bottom_id() == "50")

    @pytest.mark.parametrize("refresh", ["incoming", "reshown"])
    @pytest.mark.parametrize("long_message_id", [10, 20])
    def test_refresh_holds_position_inside_an_extra_long_bubble(
            self, qtbot, context, monkeypatch, long_message_id, refresh):
        session = context.get_local_session()
        chat_controller = context.get_controller("chat_controller")
        for action in ("refresh_rooms", "get_room_messages", "get_room_members", "mark_room_read"):
            monkeypatch.setattr(chat_controller, action, Mock())
        messages = [
            {"id": message_id, "roomId": 1, "fromUserId": 8, "createdAtEpochMs": message_id,
             "message": "\n".join("line {}".format(line) for line in range(200))
             if message_id == long_message_id else "message {}".format(message_id)}
            for message_id in range(1, 21)]
        session.chat_model.joined_rooms = [{"id": 1, "roomName": "lobby"}]
        session.chat_model.set_messages_for_room("1", messages)
        view = ChatView(session.id, context.get_controller("client_controller"), chat_controller)
        qtbot.addWidget(view)
        view.resize(700, 450)
        view.show()
        view.select_room("1")
        view.chat_action_completed(session.id, "GET_ROOM_MESSAGES_WITH_READ_POSITION", "1", "OK", "")
        qtbot.waitUntil(lambda: view.messages_list.count() == 20)
        qtbot.wait(20)

        long_item = view.messages_list.item(long_message_id - 1)
        scrollbar = view.messages_list.verticalScrollBar()
        viewport_height = view.messages_list.viewport().height()
        assert view.messages_list.visualItemRect(long_item).height() > 3 * viewport_height
        scrollbar.setValue(scrollbar.value() + view.messages_list.visualItemRect(long_item).top() +
                           viewport_height)
        qtbot.wait(20)
        held_value = scrollbar.value()
        rect = view.messages_list.visualItemRect(long_item)
        assert rect.top() < 0 and rect.bottom() > viewport_height
        assert held_value < scrollbar.maximum()

        if refresh == "incoming":
            session.chat_model.set_messages_for_room("1", [dict(message) for message in messages])
        else:
            # Selecting Chat again hides and re-shows the panel, which re-renders from the saved position.
            view.hide()
            view.show()
        qtbot.wait(20)

        assert scrollbar.value() == held_value

    def test_restore_while_collapsed_keeps_the_read_message_once_laid_out(
            self, qtbot, context, monkeypatch, chat_settings):
        session = context.get_local_session()
        chat_controller = context.get_controller("chat_controller")
        for action in ("refresh_rooms", "get_room_messages", "get_room_members"):
            monkeypatch.setattr(chat_controller, action, Mock())
        mark_read = Mock()
        monkeypatch.setattr(chat_controller, "mark_room_read", mark_read)
        session.chat_model.joined_rooms = [{"id": 1, "roomName": "lobby"}]
        session.chat_model.set_last_read_message_id_for_room("1", 25)
        session.chat_model.set_messages_for_room("1", [
            {"id": message_id, "roomId": 1, "fromUserId": 8,
             "message": "message {}".format(message_id), "createdAtEpochMs": message_id}
            for message_id in range(1, 51)])
        view = ChatView(session.id, context.get_controller("client_controller"), chat_controller)
        qtbot.addWidget(view)
        view.resize(700, 450)
        view.messages_list.setFixedHeight(0)
        view.show()
        qtbot.waitUntil(lambda: view.messages_list.viewport().height() == 0)

        def bottom_id():
            item = view.messages_list.itemAt(5, max(0, view.messages_list.viewport().height() - 2))
            return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

        def saved_positions():
            return [chat_settings.value(key) for key in chat_settings.allKeys()]

        view.select_room("1")
        view.chat_action_completed(session.id, "GET_ROOM_MESSAGES_WITH_READ_POSITION", "1", "OK", "")
        view.mark_displayed_messages_read()
        # A collapsed list shows no message, so it must not bookmark or mark anything read.
        assert saved_positions() == []
        mark_read.assert_not_called()

        view.messages_list.setMinimumHeight(0)
        view.messages_list.setMaximumHeight(QtWidgets.QWIDGETSIZE_MAX)
        view.messages_list.resize(view.messages_list.width(), 100)
        assert view.messages_list.viewport().height() > 0
        assert bottom_id() != "25"
        view.mark_displayed_messages_read()
        assert saved_positions() == []
        mark_read.assert_not_called()
        qtbot.waitUntil(lambda: bottom_id() == "25")

        # Layout-driven range clamps are not user scrolls and must not move the bookmark.
        view.messages_list.verticalScrollBar().setMaximum(0)
        qtbot.waitUntil(lambda: bottom_id() == "25")
        view.mark_displayed_messages_read()
        assert [str(position) for position in saved_positions()] == ["25"]
        mark_read.assert_not_called()

    def test_bookmark_preserves_scrollback_across_rooms_panels_and_recreated_views(
            self, qtbot, context, monkeypatch, chat_settings):
        session = context.get_local_session()
        controller = context.get_controller("chat_controller")
        for action in ("refresh_rooms", "get_room_messages", "get_room_members", "mark_room_read"):
            monkeypatch.setattr(controller, action, Mock())
        session.chat_model.joined_rooms = [
            {"id": 1, "roomName": "lobby"}, {"id": 2, "roomName": "other"}]
        messages = [{"id": number, "fromUserId": 7, "message": f"Message {number}"}
                    for number in range(1, 81)]
        session.chat_model.set_messages_for_room("1", messages)
        session.chat_model.set_last_read_message_id_for_room("1", 80)

        host = QtWidgets.QWidget()
        qtbot.addWidget(host)
        layout = QtWidgets.QVBoxLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        host.resize(700, 450)
        host.show()

        def open_view():
            view = ChatView(session.id, context.get_controller("client_controller"), controller)
            layout.addWidget(view)
            view.show()
            view.select_room("1")
            return view

        def bottom_id(view):
            item = view.messages_list.itemAt(5, view.messages_list.viewport().height() - 2)
            return item.data(Qt.ItemDataRole.UserRole) if item else None

        view = open_view()
        view.chat_action_completed(session.id, "GET_ROOM_MESSAGES_WITH_READ_POSITION", "1", "OK", "")
        qtbot.waitUntil(lambda: bottom_id(view) == "80")
        view.messages_list.scrollToItem(view.messages_list.item(24), QtWidgets.QListWidget.ScrollHint.PositionAtBottom)
        assert bottom_id(view) == "25"
        view.select_room("2")
        assert chat_settings.value(chat_settings.allKeys()[0], type=int) == 25
        view.select_room("1")
        view.chat_action_completed(session.id, "GET_MESSAGES_AFTER_ID", "1", "OK", "")
        qtbot.waitUntil(lambda: bottom_id(view) == "25")
        view.hide()
        session.chat_model.append_messages_for_room("1", [{**messages[-1], "id": 81}])
        qtbot.wait(20)
        view.show()
        qtbot.waitUntil(lambda: bottom_id(view) == "25")
        view.close()
        with qtbot.waitSignal(view.destroyed):
            view.deleteLater()

        session.chat_model.clear()
        session.chat_model.joined_rooms = [{"id": 1, "roomName": "lobby"}]
        reopened = open_view()
        # A pushed message can reach the cache before the stored read position and history.
        session.chat_model.append_messages_for_room("1", [messages[-1]])
        qtbot.wait(300)
        assert chat_settings.value(chat_settings.allKeys()[0], type=int) == 25
        controller.mark_room_read.assert_not_called()
        session.chat_model.set_last_read_message_id_for_room("1", 80)
        session.chat_model.append_messages_for_room("1", messages)
        reopened.chat_action_completed(session.id, "GET_ROOM_MESSAGES_WITH_READ_POSITION", "1", "OK", "")
        qtbot.waitUntil(lambda: bottom_id(reopened) == "25")
        controller.mark_room_read.assert_not_called()
        disk_settings = QtCore.QSettings(chat_settings.fileName(), QtCore.QSettings.Format.IniFormat)
        assert disk_settings.value(disk_settings.allKeys()[0], type=int) == 25

    @pytest.mark.parametrize("count,position,corrupted", [
        (1, 1, None), (3, 1, None), (80, 3, None), (80, 25, "invalid"), (80, 25, "9999"),
    ])
    def test_bookmarks_restore_within_history_bounds_and_handle_unavailable_positions(
            self, qtbot, context, monkeypatch, chat_settings, caplog, count, position, corrupted):
        session = context.get_local_session()
        controller = context.get_controller("chat_controller")
        for action in ("refresh_rooms", "get_room_messages", "get_room_members", "mark_room_read", "get_messages"):
            monkeypatch.setattr(controller, action, Mock())
        session.chat_model.joined_rooms = [{"id": 1, "roomName": "lobby"}]
        session.chat_model.set_messages_for_room("1", [
            {"id": number, "fromUserId": 7, "message": f"Message {number}"}
            for number in range(1, count + 1)])
        view = ChatView(session.id, context.get_controller("client_controller"), controller)
        qtbot.addWidget(view)
        view.resize(700, 450)
        view.show()
        view.select_room("1")
        qtbot.wait(300)
        assert not chat_settings.allKeys()
        controller.mark_room_read.assert_not_called()
        session.chat_model.set_last_read_message_id_for_room("1", position)
        view.chat_action_completed(session.id, "GET_ROOM_MESSAGES_WITH_READ_POSITION", "1", "OK", "")

        def restored_within_bounds():
            target = view.messages_list.visualItemRect(view.messages_list.item(position - 1))
            height = view.messages_list.viewport().height()
            return target.bottom() == height - 1 or (
                view.messages_list.visualItemRect(view.messages_list.item(0)).top() == 0 and
                0 <= target.top() and target.bottom() < height)

        qtbot.waitUntil(restored_within_bounds)
        first_rect = view.messages_list.visualItemRect(view.messages_list.item(0))
        assert first_rect.height() < view.messages_list.viewport().height()
        assert view.messages_list.verticalScrollBar().minimum() == 0
        if count <= 3:
            assert view.messages_list.verticalScrollBar().maximum() == 0
            assert view.messages_list.verticalScrollBar().value() == 0
        view.hide()
        if corrupted is not None:
            chat_settings.setValue(chat_settings.allKeys()[0], corrupted)
        else:
            position = chat_settings.value(chat_settings.allKeys()[0], type=int)
        view.show()
        qtbot.waitUntil(restored_within_bounds)
        if corrupted == "invalid":
            assert "Invalid saved chat position" in caplog.text

    @pytest.mark.parametrize("changed", ["none", "host", "port", "user", "room"])
    def test_bookmarks_are_scoped_by_endpoint_user_and_room(
            self, qtbot, context, monkeypatch, changed):
        session = context.get_local_session()
        controller = context.get_controller("chat_controller")
        for action in ("refresh_rooms", "get_room_messages", "get_room_members", "mark_room_read"):
            monkeypatch.setattr(controller, action, Mock())
        messages = [{"id": number, "fromUserId": 7, "message": f"Message {number}"}
                    for number in range(1, 81)]

        def open_view(target_session, room):
            target_session.chat_model.joined_rooms = [{"id": int(room), "roomName": "lobby"}]
            target_session.chat_model.set_messages_for_room(room, messages)
            target_session.chat_model.set_last_read_message_id_for_room(room, 80)
            view = ChatView(target_session.id, context.get_controller("client_controller"), controller)
            qtbot.addWidget(view)
            view.resize(700, 450)
            view.show()
            view.select_room(room)
            view.chat_action_completed(
                target_session.id, "GET_ROOM_MESSAGES_WITH_READ_POSITION", room, "OK", "")
            return view

        view = open_view(session, "1")
        view.messages_list.scrollToItem(view.messages_list.item(24), QtWidgets.QListWidget.ScrollHint.PositionAtBottom)
        view.hide()
        factory = SessionFactory.instance()
        new_id = factory.create_session(
            "other-host" if changed == "host" else session.address,
            str(session.port + 1 if changed == "port" else session.port),
            "99" if changed == "user" else session.user_id, "", "", False, context.message_container)
        reopened = open_view(factory.get_session(new_id), "2" if changed == "room" else "1")
        expected = 25 if changed == "none" else 80
        qtbot.waitUntil(lambda: reopened.messages_list.visualItemRect(
            reopened.messages_list.item(expected - 1)).bottom() == reopened.messages_list.viewport().height() - 1)

    def test_position_save_failure_is_logged_and_shown(
            self, qtbot, context, monkeypatch, chat_settings, caplog):
        session = context.get_local_session()
        controller = context.get_controller("chat_controller")
        for action in ("refresh_rooms", "get_room_messages", "get_room_members", "mark_room_read"):
            monkeypatch.setattr(controller, action, Mock())
        session.chat_model.joined_rooms = [{"id": 1, "roomName": "lobby"}]
        session.chat_model.set_messages_for_room("1", [{"id": 1, "fromUserId": 7, "message": "Message"}])
        session.chat_model.set_last_read_message_id_for_room("1", 1)
        view = ChatView(session.id, context.get_controller("client_controller"), controller)
        qtbot.addWidget(view)
        view.show()
        view.select_room("1")
        view.chat_action_completed(session.id, "GET_ROOM_MESSAGES_WITH_READ_POSITION", "1", "OK", "")
        monkeypatch.setattr(chat_settings, "status", Mock(return_value=QtCore.QSettings.Status.AccessError))
        view.mark_displayed_messages_read()
        assert "Could not save chat position" in view.status_label.text()
        assert "Could not save chat view position" in caplog.text

    @pytest.mark.parametrize("scheme", BUNDLED_SCHEMES)
    def test_sender_colors_use_theme_without_early_repeats_and_align_messages(
            self, qtbot, context, monkeypatch, chat_theme, scheme):
        apply_color_scheme(chat_theme, scheme)
        session = context.get_local_session()
        controller = context.get_controller("chat_controller")
        for action in ("refresh_rooms", "get_room_messages", "get_room_members"):
            monkeypatch.setattr(controller, action, Mock())
        palette = chat_theme.palette()
        colors = {palette.color(role).name() for role in (
            QtGui.QPalette.ColorRole.Text, QtGui.QPalette.ColorRole.Link, QtGui.QPalette.ColorRole.LinkVisited, QtGui.QPalette.ColorRole.BrightText)}
        colors.update(status_color(role).name() for role in ("attention", "outgoing"))
        senders = [str(session.user_id)] + [str(number) for number in range(100, 100 + len(colors))]
        senders += [senders[0], senders[1]]
        messages = [{"id": index, "fromUserId": sender, "message": "Message"}
                    for index, sender in enumerate(senders, 1)]
        session.chat_model.set_messages_for_room("1", messages)
        view = ChatView(session.id, context.get_controller("client_controller"), controller)
        qtbot.addWidget(view)
        view.select_room("1")
        assigned = {}
        for index, sender in enumerate(senders):
            item = view.messages_list.item(index)
            color = item.foreground().color().name()
            assert color in colors
            if sender in assigned:
                assert color == assigned[sender]
            elif len(assigned) < len(colors):
                assert color not in assigned.values()
            assigned[sender] = color
            alignment = Qt.AlignmentFlag.AlignRight if sender == str(session.user_id) else Qt.AlignmentFlag.AlignLeft
            assert item.textAlignment() & Qt.AlignmentFlag.AlignHorizontal_Mask == alignment
        view.chat_model_changed()
        assert [view.messages_list.item(index).foreground().color().name()
                for index in range(len(senders))] == [assigned[sender] for sender in senders]

    @pytest.mark.parametrize("scheme", BUNDLED_SCHEMES)
    def test_chat_renders_readable_bubbles_on_opposite_sides(self, qtbot, context, monkeypatch, chat_theme, scheme):
        apply_color_scheme(chat_theme, scheme)
        session = context.get_local_session()
        controller = context.get_controller("chat_controller")
        for action in ("refresh_rooms", "get_room_messages", "get_room_members"):
            monkeypatch.setattr(controller, action, Mock())
        session.chat_model.set_messages_for_room("1", [
            {"id": 1, "fromUserId": 100, "message": "Hello"},
            {"id": 2, "fromUserId": session.user_id, "message": "Hello"},
        ])
        view = ChatView(session.id, context.get_controller("client_controller"), controller)
        qtbot.addWidget(view)
        view.resize(550, 550)
        view.show()
        view.select_room("1")

        transcript = view.messages_list
        viewport = transcript.viewport()
        image = viewport.grab().toImage().scaled(viewport.size())
        text = transcript.palette().color(QtGui.QPalette.ColorRole.Text)
        base = transcript.palette().color(QtGui.QPalette.ColorRole.Base)
        colors = []
        for index, outgoing in enumerate((False, True)):
            row = transcript.visualItemRect(transcript.item(index))
            y = row.bottom() - 7
            left, right = 24, viewport.width() - 25
            inside, outside = (right, left) if outgoing else (left, right)
            bubble = image.pixelColor(inside, y)
            assert bubble != base
            assert image.pixelColor(outside, y) == base
            assert image.pixelColor(viewport.width() // 2, y) == base
            assert contrast_ratio(text, bubble) >= 4.5
            colors.append(bubble)
        assert colors[0] != colors[1]

    def test_chat_bubble_wraps_long_lines_when_resized(self, qtbot, context, monkeypatch):
        session = context.get_local_session()
        controller = context.get_controller("chat_controller")
        for action in ("refresh_rooms", "get_room_messages", "get_room_members"):
            monkeypatch.setattr(controller, action, Mock())
        body = "First line\n" + "W" * 140
        session.chat_model.set_messages_for_room("1", [
            {"id": 1, "fromUserId": 100, "message": body},
            {"id": 2, "fromUserId": session.user_id, "message": "Short reply"},
        ])
        view = ChatView(session.id, context.get_controller("client_controller"), controller)
        qtbot.addWidget(view)
        view.resize(750, 650)
        view.show()
        view.select_room("1")
        transcript = view.messages_list
        first, second = transcript.item(0), transcript.item(1)
        wide_height = transcript.visualItemRect(first).height()
        assert wide_height > transcript.visualItemRect(second).height()

        view.resize(370, 650)
        qtbot.waitUntil(lambda: transcript.visualItemRect(first).height() > wide_height and
                        transcript.visualItemRect(first).bottom() < transcript.visualItemRect(second).top())
        assert first.text().endswith(body)
        assert transcript.horizontalScrollBar().maximum() == 0

    def test_only_creator_or_admin_can_kick_non_admins(self, qtbot, context, monkeypatch):
        session = context.get_local_session()
        chat_controller = context.get_controller("chat_controller")
        for action in ("refresh_rooms", "get_room_messages", "get_room_members"):
            monkeypatch.setattr(chat_controller, action, Mock())
        kick = Mock()
        monkeypatch.setattr(chat_controller, "kick_room_member", kick)
        monkeypatch.setattr(QtWidgets.QMessageBox, "question", Mock(return_value=QtWidgets.QMessageBox.StandardButton.Yes))
        session.chat_model.created_rooms = [{"id": 1, "roomName": "lobby"}]
        session.chat_model.joined_rooms = [{"id": 1, "roomName": "lobby"}]
        session.chat_model.set_members_for_room("1", [
            {"userId": session.user_id, "userName": "creator", "status": "ONLINE",
             "membershipStatus": "JOINED", "administrator": False},
            {"userId": 7, "userName": "member", "status": "OFFLINE",
             "membershipStatus": "JOINED", "administrator": False},
            {"userId": 9, "userName": "admin", "status": "ONLINE",
             "membershipStatus": "INVITED", "administrator": True},
            {"userId": 10, "userName": "unknown", "status": "ONLINE",
             "membershipStatus": "JOINED"},
        ])
        view = ChatView(session.id, context.get_controller("client_controller"), chat_controller)
        qtbot.addWidget(view)
        view.select_room("1")

        member = next(view.members_list.item(index) for index in range(view.members_list.count())
                      if view.members_list.item(index).data(Qt.ItemDataRole.UserRole) == "7")
        view.members_list.setCurrentItem(member)
        assert view.kick_member_button.isEnabled()
        view.kick_selected_user()
        kick.assert_called_once_with(session.id, "1", 7)

        admin = next(view.members_list.item(index) for index in range(view.members_list.count())
                     if view.members_list.item(index).data(Qt.ItemDataRole.UserRole) == "9")
        view.members_list.setCurrentItem(admin)
        assert not view.kick_member_button.isEnabled()
        view.kick_selected_user()
        kick.assert_called_once_with(session.id, "1", 7)

        session.chat_model.is_administrator = True
        view.chat_model_changed()
        admin = next(view.members_list.item(index) for index in range(view.members_list.count())
                     if view.members_list.item(index).data(Qt.ItemDataRole.UserRole) == "9")
        view.members_list.setCurrentItem(admin)
        assert not view.kick_member_button.isEnabled()
        view.kick_selected_user()
        kick.assert_called_once_with(session.id, "1", 7)

        unknown = next(view.members_list.item(index) for index in range(view.members_list.count())
                       if view.members_list.item(index).data(Qt.ItemDataRole.UserRole) == "10")
        view.members_list.setCurrentItem(unknown)
        assert not view.kick_member_button.isEnabled()

        session.chat_model.is_administrator = False
        session.chat_model.created_rooms = []
        view.chat_model_changed()
        member = next(view.members_list.item(index) for index in range(view.members_list.count())
                      if view.members_list.item(index).data(Qt.ItemDataRole.UserRole) == "7")
        view.members_list.setCurrentItem(member)
        assert not view.kick_member_button.isEnabled()
        view.kick_selected_user()
        kick.assert_called_once_with(session.id, "1", 7)
        session.chat_model.is_administrator = True
        view.chat_model_changed()
        member = next(view.members_list.item(index) for index in range(view.members_list.count())
                      if view.members_list.item(index).data(Qt.ItemDataRole.UserRole) == "7")
        view.members_list.setCurrentItem(member)
        assert view.kick_member_button.isEnabled()
        own = next(view.members_list.item(index) for index in range(view.members_list.count())
                   if view.members_list.item(index).data(Qt.ItemDataRole.UserRole) == str(session.user_id))
        view.members_list.setCurrentItem(own)
        assert not view.kick_member_button.isEnabled()

    def test_room_members_are_listed_with_offline_users_darker(self, qtbot, context, monkeypatch):
        session = context.get_local_session()
        chat_controller = context.get_controller("chat_controller")
        monkeypatch.setattr(chat_controller, "refresh_rooms", lambda *_: None)
        monkeypatch.setattr(chat_controller, "get_room_messages", lambda *_: None)
        member_requests = []
        monkeypatch.setattr(chat_controller, "get_room_members",
                            lambda session_id, room_key: member_requests.append(room_key))

        session.chat_model.joined_rooms = [{"id": 1, "roomName": "lobby"}]
        view = ChatView(session.id, context.get_controller("client_controller"), chat_controller)
        qtbot.addWidget(view)
        view.show()
        view.chat_model_changed()
        view.select_room("1")
        assert "1" in member_requests

        session.chat_model.set_members_for_room("1", [
            {"userId": 7, "userName": "zed", "status": "OFFLINE"},
            {"userId": 8, "userName": "amy", "status": "ONLINE"},
        ])

        qtbot.waitUntil(lambda: view.members_list.count() == 2)
        online, offline = view.members_list.item(0), view.members_list.item(1)
        assert online.text() == "amy"
        assert offline.text() == "zed"
        assert offline.foreground().color() == ChatView.OFFLINE_MEMBER_COLOR
        assert online.foreground().color() != ChatView.OFFLINE_MEMBER_COLOR
        assert online.flags() & Qt.ItemFlag.ItemIsSelectable
        assert ChatView.MEMBER_REFRESH_INTERVAL_MS == 5000

        member_requests.clear()
        view.refresh_room_members()
        assert member_requests == ["1"]
        view.hide()

    def test_member_selection_survives_refresh_but_not_removal_or_room_change(
            self, qtbot, context, monkeypatch):
        session = context.get_local_session()
        controller = context.get_controller("chat_controller")
        for action in ("refresh_rooms", "get_room_messages", "get_room_members"):
            monkeypatch.setattr(controller, action, Mock())
        rooms = [{"id": 1, "roomName": "lobby"}, {"id": 2, "roomName": "other"}]
        session.chat_model.created_rooms = rooms
        session.chat_model.joined_rooms = rooms
        members = [
            {"userId": 7, "userName": "amy", "status": "ONLINE", "administrator": False},
            {"userId": 8, "userName": "zed", "status": "OFFLINE", "administrator": False},
        ]
        session.chat_model.set_members_for_room("1", members)
        session.chat_model.set_members_for_room("2", members)
        view = ChatView(session.id, context.get_controller("client_controller"), controller)
        qtbot.addWidget(view)
        view.select_room("1")
        view.members_list.setCurrentItem(view.members_list.item(0))
        assert view.kick_member_button.isEnabled()

        updated = [{**members[0], "status": "OFFLINE", "administrator": True},
                   {**members[1], "status": "ONLINE"}]
        session.chat_model.set_members_for_room("1", updated)
        qtbot.waitUntil(lambda: view.members_list.item(0).data(Qt.ItemDataRole.UserRole) == "8")
        assert view.members_list.currentItem().data(Qt.ItemDataRole.UserRole) == "7"
        assert view.members_list.currentItem().isSelected()
        assert not view.kick_member_button.isEnabled()

        view.select_room("2")
        assert not view.members_list.selectedItems()
        assert not view.kick_member_button.isEnabled()
        view.members_list.setCurrentItem(view.members_list.item(0))
        session.chat_model.set_members_for_room("2", [members[1]])
        qtbot.waitUntil(lambda: view.members_list.count() == 1)
        assert not view.members_list.selectedItems()
        assert not view.kick_member_button.isEnabled()

    @pytest.mark.parametrize("push_enabled", [False, True])
    def test_member_timer_refreshes_presence_and_membership_only_while_visible(
            self, qtbot, context, monkeypatch, push_enabled):
        session = context.get_local_session()
        controller = context.get_controller("chat_controller")
        for action in ("refresh_rooms", "get_room_messages", "get_messages", "mark_room_read"):
            monkeypatch.setattr(controller, action, Mock())
        monkeypatch.setattr(ChatView, "MEMBER_REFRESH_INTERVAL_MS", 20)
        session.chat_model.push_enabled = push_enabled
        session.chat_model.joined_rooms = [
            {"id": 1, "roomName": "lobby"}, {"id": 2, "roomName": "other"}]
        members = [{"userId": 7, "userName": "amy", "status": "OFFLINE"}]
        requests = []

        def fetch_members(session_id, room_key):
            assert session_id == session.id
            requests.append(room_key)
            session.chat_model.set_members_for_room(room_key, members.copy())

        monkeypatch.setattr(controller, "get_room_members", fetch_members)
        view = ChatView(session.id, context.get_controller("client_controller"), controller)
        qtbot.addWidget(view)
        view.show()
        qtbot.wait(50)
        assert requests == []
        view.chat_model_changed()
        view.select_room("1")
        qtbot.waitUntil(lambda: view.members_list.count() == 1)
        assert view.members_list.item(0).toolTip() == "Offline"

        members[0] = {**members[0], "status": "ONLINE"}
        members.append({"userId": 8, "userName": "zed", "status": "ONLINE"})
        qtbot.waitUntil(lambda: view.members_list.count() == 2)
        assert view.members_list.item(0).toolTip() == "Online"

        members[0] = {**members[0], "status": "OFFLINE"}
        qtbot.waitUntil(lambda: view.members_list.item(0).text() == "zed")
        assert view.members_list.item(1).toolTip() == "Offline"

        members.pop()
        qtbot.waitUntil(lambda: view.members_list.count() == 1)
        view.select_room("2")
        requests.clear()
        qtbot.waitUntil(lambda: len(requests) >= 2)
        assert set(requests) == {"2"}

        view.hide()
        requests.clear()
        qtbot.wait(60)
        assert requests == []
        members[0] = {**members[0], "status": "ONLINE"}
        view.show()
        assert requests == ["2"]
        qtbot.waitUntil(lambda: view.members_list.item(0).toolTip() == "Online")
        qtbot.waitUntil(lambda: len(requests) >= 2)

    def test_member_refresh_errors_are_visible_and_retryable(self, qtbot, context, monkeypatch, caplog):
        session = context.get_local_session()
        controller = context.get_controller("chat_controller")
        for action in ("refresh_rooms", "get_room_messages"):
            monkeypatch.setattr(controller, action, Mock())
        fetch = Mock(side_effect=OSError("Connection lost"))
        monkeypatch.setattr(controller, "get_room_members", fetch)
        view = ChatView(session.id, context.get_controller("client_controller"), controller)
        qtbot.addWidget(view)
        view.select_room("1")
        assert view.status_label.text() == "Connection lost"
        assert "Chat member refresh failed" in caplog.text
        view.chat_action_completed(session.id, "GET_ROOM_MEMBERS", "1", "NOT_AUTHORIZED", "Access denied")
        assert view.status_label.text() == "Access denied"
        fetch.side_effect = None
        view.refresh_room_members()
        assert fetch.call_count >= 2
        view.chat_action_completed(session.id, "GET_ROOM_MEMBERS", "1", "OK", "")
        assert view.status_label.text() == ""

    def test_room_creator_name_uses_attention_color(self, qtbot, context, monkeypatch):
        session = context.get_local_session()
        chat_controller = context.get_controller("chat_controller")
        monkeypatch.setattr(chat_controller, "refresh_rooms", lambda *_: None)
        monkeypatch.setattr(chat_controller, "get_room_messages", lambda *_: None)
        monkeypatch.setattr(chat_controller, "get_room_members", lambda *_: None)

        session.chat_model.created_rooms = [{"id": 1, "roomName": "lobby"}]
        session.chat_model.set_members_for_room("1", [
            {"userId": session.user_id, "userName": "creator", "status": "ONLINE"},
            {"userId": 7, "userName": "member", "status": "ONLINE"},
        ])
        view = ChatView(session.id, context.get_controller("client_controller"), chat_controller)
        qtbot.addWidget(view)
        view.select_room("1")

        creator = next(view.members_list.item(index) for index in range(view.members_list.count())
                       if view.members_list.item(index).text() == "creator")
        member = next(view.members_list.item(index) for index in range(view.members_list.count())
                      if view.members_list.item(index).text() == "member")
        assert creator.foreground().color() == status_color("attention")
        assert member.foreground().color() != status_color("attention")
