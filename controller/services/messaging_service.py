import json

from controller.services.base_service import BaseService
from controller.services.messaging.MessageCreator import MessageCreator
from controller.services.session.session_factory import SessionFactory


class MessagingService(BaseService):
    def __init__(self, network):
        super().__init__(network)

    def get_all_message_topics(self, session_id: str) -> None:
        payload = ""
        get_all_topics = \
            MessageCreator.create_socket_message(session_id, "MessageBoardComponent", "GET_TOPICS", payload)
        SessionFactory.instance().get_session(session_id).network.send_bytes(get_all_topics)

    def add_message_topic(self, session_id: str, name: str) -> None:
        payload = json.dumps({
            "topics": [{"name": name}]
        }, separators=(",", ":"))
        add_topic = MessageCreator.create_socket_message(
            session_id, "MessageBoardComponent", "ADD_TOPIC", payload)
        SessionFactory.instance().get_session(session_id).network.send_bytes(add_topic)

    def remove_message_topic(self, session_id: str, topic_id: str) -> None:
        payload = json.dumps({
            "topics": [{"id": int(topic_id)}]
        }, separators=(",", ":"))
        remove_topic = MessageCreator.create_socket_message(
            session_id, "MessageBoardComponent", "DELETE_TOPIC", payload)
        SessionFactory.instance().get_session(session_id).network.send_bytes(remove_topic)

    def update_message_topic(self, session_id: str, topic_id: str, name: str) -> None:
        payload = json.dumps({
            "topics": [{"id": int(topic_id), "name": name}]
        }, separators=(",", ":"))
        update_topic = MessageCreator.create_socket_message(
            session_id, "MessageBoardComponent", "UPDATE_TOPIC", payload)
        SessionFactory.instance().get_session(session_id).network.send_bytes(update_topic)

    def add_message(self, session_id: str, topic_id: str, author_user_id: str,
                    title: str, body: str) -> None:
        payload = json.dumps({
            "topicId": int(topic_id),
            "messages": [{
                "id": 0,
                "private": False,
                "authorUserId": int(author_user_id),
                "title": title,
                "body": body
            }]
        }, separators=(",", ":"))
        add_message = MessageCreator.create_socket_message(
            session_id, "MessageBoardComponent", "ADD_MESSAGE", payload)
        SessionFactory.instance().get_session(session_id).network.send_bytes(add_message)

    def update_message(self, session_id: str, topic_id: str, thread_id: str, message_id: str,
                        author_user_id: str, title: str, body: str) -> None:
        payload = json.dumps({
            "topicId": int(topic_id),
            "threadId": int(thread_id),
            "messages": [{
                "id": int(message_id),
                "private": False,
                "authorUserId": int(author_user_id),
                "title": title,
                "body": body
            }]
        }, separators=(",", ":"))
        update_message = MessageCreator.create_socket_message(
            session_id, "MessageBoardComponent", "UPDATE_MESSAGE", payload)
        SessionFactory.instance().get_session(session_id).network.send_bytes(update_message)

    def get_messages_by_topic(self, session_id: str, topic_id: str) -> None:
        payload = json.dumps({"topicId": int(topic_id)}, separators=(",", ":"))
        get_messages = MessageCreator.create_socket_message(
            session_id, "MessageBoardComponent", "GET_MESSAGES_BY_TOPIC", payload)
        SessionFactory.instance().get_session(session_id).network.send_bytes(get_messages)

    def delete_message(self, session_id: str, topic_id: str, message_id: str) -> None:
        payload = json.dumps({
            "topicId": int(topic_id),
            "messages": [{
                "id": int(message_id)
            }]
        }, separators=(",", ":"))
        delete_message = MessageCreator.create_socket_message(
            session_id, "MessageBoardComponent", "DELETE_MESSAGE", payload)
        SessionFactory.instance().get_session(session_id).network.send_bytes(delete_message)

    def remove_message(self, session_id: str, topic_id: str, message_id: str) -> None:
        self.delete_message(session_id, topic_id, message_id)


