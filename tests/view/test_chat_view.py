from PyQt5.QtCore import Qt
from tests.base_server_test_with_ui import BaseServerTestWithUi
from view.custom_ui_components.remote_client.views.chat_view import ChatView


class TestChatView(BaseServerTestWithUi):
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
        view.select_room("lobby")

        session.chat_model.set_messages_for_room("lobby", [
            {
                "id": message_id,
                "roomKey": "lobby",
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
        view.select_room("lobby")
        assert "lobby" in member_requests

        session.chat_model.set_members_for_room("lobby", [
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
        assert member_requests == ["lobby"]
        view.hide()

    def test_room_creator_name_is_yellow(self, qtbot, context, monkeypatch):
        session = context.get_local_session()
        chat_controller = context.get_controller("chat_controller")
        monkeypatch.setattr(chat_controller, "refresh_rooms", lambda *_: None)
        monkeypatch.setattr(chat_controller, "get_room_messages", lambda *_: None)
        monkeypatch.setattr(chat_controller, "get_room_members", lambda *_: None)

        session.chat_model.created_rooms = [{"id": 1, "roomName": "lobby"}]
        session.chat_model.set_members_for_room("lobby", [
            {"userId": session.user_id, "userName": "creator", "status": "ONLINE"},
            {"userId": 7, "userName": "member", "status": "ONLINE"},
        ])
        view = ChatView(session.id, context.get_controller("client_controller"), chat_controller)
        qtbot.addWidget(view)
        view.select_room("lobby")

        creator = next(view.members_list.item(index) for index in range(view.members_list.count())
                       if view.members_list.item(index).text() == "creator")
        member = next(view.members_list.item(index) for index in range(view.members_list.count())
                      if view.members_list.item(index).text() == "member")
        assert creator.foreground().color() == ChatView.CREATOR_MEMBER_COLOR
        assert member.foreground().color() != ChatView.CREATOR_MEMBER_COLOR
