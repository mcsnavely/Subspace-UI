import base64

from controller.services.base_service import BaseService
from controller.services.messaging.MessageCreator import MessageCreator
from controller.services.session.session_factory import SessionFactory
from utils.utilities import encode


class WelcomeService(BaseService):
    def __init__(self, network):
        super().__init__(network)

    def get_all_welcome_assets(self, session_id: str) -> None:
        payload = ""
        get_all_welcome_assets_message = \
            MessageCreator.create_socket_message(session_id, "WelcomeComponent", "GET_ALL_WELCOME_ENTRIES", payload)
        SessionFactory.instance().get_session(session_id).network.send_bytes(get_all_welcome_assets_message)

    def get_single_welcome_asset(self, session_id: str, id_: str, sequence: str) -> None:
        payload = '{"Id": %s, "Sequence": %s}' % (id_, sequence)

        get_single_welcome_asset_message = \
            MessageCreator.create_socket_message(session_id, "WelcomeComponent", "GET_WELCOME_ENTRY", payload)
        SessionFactory.instance().get_session(session_id).network.send_bytes(get_single_welcome_asset_message)

    def insert_welcome_asset(self, session_id: str, sequence: str, content_type: str, content: str) -> None:
        payload = '{"Sequence": %s, "ContentType": %s, "Content": "%s" }' %(sequence, content_type, encode(content))

        insert_single_welcome_asset_message = \
            MessageCreator.create_socket_message(session_id, "WelcomeComponent", "ADD_WELCOME_ENTRY", payload)
        SessionFactory.instance().get_session(session_id).network.send_bytes(insert_single_welcome_asset_message)

    def update_welcome_asset(self, session_id: str, id_: str, sequence: str, content_type: str, content: str) -> None:
        payload = '{"Id": %s, "Sequence": %s, "ContentType": %s, "Content": "%s" }' %(id_, sequence, content_type, encode(content))

        update_single_welcome_asset_message = \
            MessageCreator.create_socket_message(session_id, "WelcomeComponent", "UPDATE_WELCOME_ENTRY", payload)
        SessionFactory.instance().get_session(session_id).network.send_bytes(update_single_welcome_asset_message)

    def delete_single_welcome_asset(self, session_id: str, id_: str) -> None:
        payload = '{"Id": %s}' % id_

        delete_single_welcome_asset_message = \
            MessageCreator.create_socket_message(session_id, "WelcomeComponent", "REMOVE_WELCOME_ENTRY", payload)
        SessionFactory.instance().get_session(session_id).network.send_bytes(delete_single_welcome_asset_message)
