import base64
import json

from PyQt5.QtCore import Qt
from unittest.mock import Mock
from PyQt5 import QtWidgets
from utils.color_scheme import status_color
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from tests.base_server_test_with_ui import BaseServerTestWithUi
from view.custom_ui_components.remote_client.views.chat_view import ChatView


class TestChatView(BaseServerTestWithUi):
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
        view.message_input.setText("A message after rejected creation")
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
        assert not online.flags() & Qt.ItemIsSelectable
        assert ChatView.MEMBER_REFRESH_INTERVAL_MS == 30000

        member_requests.clear()
        view.refresh_room_members()
        assert member_requests == ["1"]
        view.hide()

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
