import json

from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.services.messaging_service import MessagingService
from controller.services.network_service import NetworkService
from controller.services.session.remote_session import RemoteSession
from controller.services.session.session_factory import SessionFactory
from controller.data_transfer_objects.messaging_model_dto import TopicBuilder
from utils.utilities import decode_and_parse

class MessagingController:

    """
    Initializes the MessagingController.  There is no need to also call register_session with the same network as the
    passed service object(s).  These will get the listeners by default.
    """
    def __init__(self, messaging_service: MessagingService):
        self.messaging_service = messaging_service
        self.__last_topic_id = {}
        self.__register_listeners(messaging_service.network)  # add listeners to the default network connection

    def __register_listeners(self, network: NetworkService) -> None:
        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("responseCode", "OK")
            .having("targetAction", "GET_TOPICS")
            .build(),
            self.received_list_topics_response)
        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("responseCode", "OK")
            .having("targetAction", "ADD_TOPIC")
            .build(),
            self.topic_added)
        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("responseCode", "OK")
            .having("targetAction", "DELETE_TOPIC")
            .build(),
            self.topic_deleted)
        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("responseCode", "OK")
            .having("targetAction", "UPDATE_TOPIC")
            .build(),
            self.topic_updated)
        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("responseCode", "OK")
            .having("targetAction", "ADD_MESSAGE")
            .build(),
            self.message_added)
        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("responseCode", "OK")
            .having("targetAction", "UPDATE_MESSAGE")
            .build(),
            self.message_updated)
        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("responseCode", "OK")
            .having("targetAction", "DELETE_MESSAGE")
            .build(),
            self.message_deleted)
        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("responseCode", "OK")
            .having("targetAction", "GET_MESSAGES_BY_TOPIC")
            .build(),
            self.received_messages_by_topic)
        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("responseCode", "OK")
            .having("targetAction", "GET_ALL_USERS")
            .build(),
            self.received_all_users)

    """
    Because multiple sessions use this controller, the controller cannot only listen to the session passed in its 
    initialization.  Each new session will need to call this method to add listeners to its network connection.
    """
    def register_session(self, session: RemoteSession) -> None:
        print("-=[ Adding welcome_controller listeners to session ", session.id, " ]=-")
        self.__register_listeners(session.network)
        self.get_all_topics(session.id)

    def get_topics_when_updated(self, resp):
        print("GET topics WHEN UPDATED controller")
        resp = resp.decode("utf-8")
        resp = json.loads(resp)
        self.get_all_topics(resp["requestId"])

    def get_all_topics(self, session_id: str) -> None:
        self.messaging_service.get_all_message_topics(session_id)

    def get_all_users(self, session_id: str) -> None:
        self.messaging_service.get_all_users(session_id)

    def add_topic(self, session_id: str, name: str) -> None:
        self.messaging_service.add_message_topic(session_id, name)

    def delete_topic(self, session_id: str, topic_id: str) -> None:
        self.messaging_service.remove_message_topic(session_id, topic_id)

    def update_topic(self, session_id: str, topic_id: str, name: str) -> None:
        self.messaging_service.update_message_topic(session_id, topic_id, name)

    def add_message(self, session_id: str, topic_id: str, author_user_id: str,
                    title: str, body: str, recipient_ids=None, is_private: bool = False,
                    thread_id=None) -> None:
        self.__last_topic_id[session_id] = str(topic_id)
        self.messaging_service.add_message(
            session_id, topic_id, author_user_id, title, body, recipient_ids or [], is_private=is_private,
            thread_id=thread_id)

    def update_message(self, session_id: str, topic_id: str, thread_id: str, message_id: str,
                        author_user_id: str, title: str, body: str, recipient_ids=None,
                        is_private: bool = False) -> None:
        self.__last_topic_id[session_id] = str(topic_id)
        self.messaging_service.update_message(
            session_id, topic_id, thread_id, message_id, author_user_id, title, body, recipient_ids or [],
            is_private=is_private)

    def delete_message(self, session_id: str, topic_id: str, message_id: str) -> None:
        self.__last_topic_id[session_id] = str(topic_id)
        self.messaging_service.delete_message(session_id, topic_id, message_id)

    def remove_message(self, session_id: str, topic_id: str, message_id: str) -> None:
        self.delete_message(session_id, topic_id, message_id)

    def get_messages_by_topic(self, session_id: str, topic_id: str) -> None:
        self.__last_topic_id[session_id] = str(topic_id)
        self.messaging_service.get_messages_by_topic(session_id, topic_id)

    def topic_added(self, resp) -> None:
        resp = resp.decode("utf-8") if isinstance(resp, bytes) else resp
        self.get_all_topics(json.loads(resp)["requestId"])

    def topic_deleted(self, resp) -> None:
        resp = resp.decode("utf-8") if isinstance(resp, bytes) else resp
        self.get_all_topics(json.loads(resp)["requestId"])

    def topic_updated(self, resp) -> None:
        resp = resp.decode("utf-8") if isinstance(resp, bytes) else resp
        self.get_all_topics(json.loads(resp)["requestId"])

    def message_added(self, resp) -> None:
        resp = resp.decode("utf-8") if isinstance(resp, bytes) else resp
        self.__refresh_messages_after_change(json.loads(resp)["requestId"])

    def message_updated(self, resp) -> None:
        resp = resp.decode("utf-8") if isinstance(resp, bytes) else resp
        self.__refresh_messages_after_change(json.loads(resp)["requestId"])

    def message_deleted(self, resp) -> None:
        resp = resp.decode("utf-8") if isinstance(resp, bytes) else resp
        self.__refresh_messages_after_change(json.loads(resp)["requestId"])

    def __refresh_messages_after_change(self, session_id: str) -> None:
        topic_id = self.__last_topic_id.get(session_id)
        if topic_id:
            self.get_messages_by_topic(session_id, topic_id)
        else:
            self.get_all_topics(session_id)


    def received_messages_by_topic(self, resp) -> None:
        resp = json.loads(resp.decode("utf-8") if isinstance(resp, bytes) else resp)
        session = SessionFactory.instance().get_session(resp["requestId"])
        session.messages_model.contents = decode_and_parse(resp["payload"]) or []

    def received_all_users(self, resp) -> None:
        resp = json.loads(resp.decode("utf-8") if isinstance(resp, bytes) else resp)
        session = SessionFactory.instance().get_session(resp["requestId"])
        if session is not None:
            session.users_model.contents = decode_and_parse(resp["payload"]) or []

    # This can be called from multiple sessions.  All models must be placed into each remote_session object.  When updated,
    # retrieve the session by id, and set the model.
    def received_list_topics_response(self, resp) -> None:
        print("received list topics response: " + str(resp))
        resp = json.loads(resp)
        session_id = resp["requestId"]
        session = SessionFactory.instance().get_session(session_id)

        payload = decode_and_parse(resp["payload"])
        topics = []
        print(f"decoded and parsed payload: {payload}")
        if payload is not None:
            print(f"payload length: {len(payload)}")
            for i in range(len(payload)):
                print(f"payload {i}: {payload[i]}")
                topic = ((TopicBuilder()
                    .with_id(str(payload[i]["id"]))
                    .with_name(payload[i]["name"])
                    .with_requires_role_id(payload[i]["requiresRoleId"]))
                    .build())
                print(f"topic number {i} built")
                topics.append(topic)
            print(f"Topics size: {len(topics)}")
            session.topics_model.contents = topics
        else:
            session.topics_model.contents = []

