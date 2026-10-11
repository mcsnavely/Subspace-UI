import json

from controller.services.messaging.MessageCreator import MessageCreator
from controller.services.session.session_factory import SessionFactory


class ChatService:
    def send_action(self, session_id: str, request_id: str, action: str, payload: dict) -> None:
        session = SessionFactory.instance().get_session(session_id)
        if session is None:
            raise RuntimeError("Cannot send chat request for an inactive session")

        message = MessageCreator.create_socket_message(
            request_id, "ChatComponent", action, json.dumps(payload, separators=(",", ":")))
        session.network.send_bytes(message)

