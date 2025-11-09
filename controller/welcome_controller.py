import json

from controller.data_transfer_objects.welcome_model import WelcomeAssetBuilder
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.services.network_service import NetworkService
from controller.services.session.remote_session import RemoteSession
from controller.services.session.session_factory import SessionFactory
from controller.services.welcome_service import WelcomeService
from utils.utilities import decode_and_parse, decode


class WelcomeController:

    """
    Initializes the WelcomeController.  There is no need to also call register_session with the same network as the
    passed service object(s).  These will get the listeners by default.
    """
    def __init__(self, welcome_service: WelcomeService):
        self.welcome_service = welcome_service
        self.__register_listeners(welcome_service.network)  # add listeners to the default network connection

    def __register_listeners(self, network: NetworkService) -> None:
        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "GET_ALL_WELCOME_ENTRIES")
            .build(),
            self.received_asset_response)

        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("targetAction", "GET_WELCOME_ENTRY")
            .build(),
            self.received_asset_response)

        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("responseCode", "OK")
            .having("targetAction", "ADD_WELCOME_ENTRY")
            .build(),
            self.get_welcome_assets_when_updated)

        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("responseCode", "OK")
            .having("targetAction", "UPDATE_WELCOME_ENTRY")
            .build(),
            self.get_welcome_assets_when_updated)

        network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("responseCode", "OK")
            .having("targetAction", "REMOVE_WELCOME_ENTRY")
            .build(),
            self.get_welcome_assets_when_updated)

    """
    Because multiple sessions use this controller, the controller cannot only listen to the session passed in its 
    initialization.  Each new session will need to call this method to add listeners to its network connection.
    """
    def register_session(self, session: RemoteSession) -> None:
        print("-=[ Adding welcome_controller listeners to session ", session.id, " ]=-")
        self.__register_listeners(session.network)

    def get_all_welcome_assets(self, session_id: str) -> None:
        self.welcome_service.get_all_welcome_assets(session_id)

    def get_welcome_asset(self, session_id: str, id_: str, sequence: str) -> None:
        self.welcome_service.get_single_welcome_asset(session_id, id_, sequence)

    def insert_welcome_asset(self, session_id: str, sequence: str, content_type: str, content: str) -> None:
        self.welcome_service.insert_welcome_asset(session_id, sequence, content_type, content)

    def update_welcome_asset(self, session_id: str, id_: str, sequence: str, content_type: str, content: str) -> None:
        self.welcome_service.update_welcome_asset(session_id, id_, sequence, content_type, content)

    def delete_welcome_asset(self, session_id: str, id_: str) -> None:
        self.welcome_service.delete_single_welcome_asset(session_id, id_)

    def get_welcome_assets_when_updated(self, resp):
        print("GET get welcome assets WHEN UPDATED controller")
        resp = resp.decode("utf-8")
        resp = json.loads(resp)
        self.get_all_welcome_assets(resp["requestId"])

    # This can be called from multiple sessions.  All models must be placed into each remote_session object.  When updated,
    # retrieve the session by id, and set the model.
    # [{"Id":1,"Sequence":1,"ContentType":1,"Content":"Electric Gypsy"},{"Id":2,"Sequence":2,"ContentType":1,"Content":"System Info"}]
    def received_asset_response(self, resp) -> None:
        print("received welcome response: " + str(resp))
        resp = json.loads(resp)
        session_id = resp["requestId"]
        session = SessionFactory.instance().get_session(session_id)

        payload = decode_and_parse(resp["payload"])
        welcome_assets = []
        print(f"decoded and parsed payload: {payload}")
        if payload is not None:
            print(f"payload length: {len(payload)}")
            for i in range(len(payload)):
                print(f"payload {i}: {payload[i]}")
                asset = ((WelcomeAssetBuilder()
                    .with_id(str(payload[i]["id"]))
                    .with_sequence(payload[i]["sequence"])
                    .with_content_type(payload[i]["contentType"])
                    .with_content(decode(payload[i]["content"])))
                    .build())
                print(f"asset number {i} built")
                welcome_assets.append(asset)
            print(f"Welcome assets size: {len(welcome_assets)}")
            session.welcome_asset_model.contents = welcome_assets
        else:
            session.welcome_asset_model.contents = []

