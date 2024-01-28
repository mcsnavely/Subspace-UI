import base64
import json

from controller.data_transfer_objects.welcome_model import WelcomeAssetBuilder
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from controller.services.welcome_service import WelcomeService
from model.welcome_asset_model import WelcomeAssetModel
from utils.utilities import decode_and_parse, decode


class WelcomeController:
    def __init__(self, welcome_service: WelcomeService):
        self.welcome_service = welcome_service
        self.__welcome_model = WelcomeAssetModel()

        self.welcome_service.add_message_listener(
            MessageMatcherBuilder(False)
#            .having("responseCode", 0)
            .having("targetAction", "GET_ALL_WELCOME_ENTRIES")
            .build(),
            self.received_asset_response)

        self.welcome_service.add_message_listener(
            MessageMatcherBuilder(False)
#            .having("responseCode", 0)
            .having("targetAction", "GET_WELCOME_ENTRY")
            .build(),
            self.received_asset_response)

        self.welcome_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("responseCode", 0)
            .having("targetAction", "ADD_WELCOME_ENTRY")
            .build(),
            self.get_welcome_assets_when_updated)

        self.welcome_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("responseCode", 0)
            .having("targetAction", "UPDATE_WELCOME_ENTRY")
            .build(),
            self.get_welcome_assets_when_updated)

        self.welcome_service.add_message_listener(
            MessageMatcherBuilder(False)
            .having("responseCode", 0)
            .having("targetAction", "REMOVE_WELCOME_ENTRY")
            .build(),
            self.get_welcome_assets_when_updated)

    def get_all_welcome_assets(self) -> None:
        self.welcome_service.get_all_welcome_assets()

    def get_welcome_asset(self, id_: str, sequence: str) -> None:
        self.welcome_service.get_single_welcome_asset(id_, sequence)

    def insert_welcome_asset(self, sequence: str, content_type: str, content: str) -> None:
        self.welcome_service.insert_welcome_asset(sequence, content_type, content)

    def update_welcome_asset(self, id_: str, sequence: str, content_type: str, content: str) -> None:
        self.welcome_service.update_welcome_asset(id_, sequence, content_type, content)

    def delete_welcome_asset(self, id_: str) -> None:
        self.welcome_service.delete_single_welcome_asset(id_)

    def get_welcome_assets_when_updated(self, resp):
        print("GET get welcome assets WHEN UPDATED controller")
        self.get_all_welcome_assets()

    # [{"Id":1,"Sequence":1,"ContentType":1,"Content":"Electric Gypsy"},{"Id":2,"Sequence":2,"ContentType":1,"Content":"System Info"}]
    def received_asset_response(self, resp) -> None:
        resp = json.loads(resp)
        payload = decode_and_parse(resp["payload"])
        welcome_assets = []
        print(payload)
        if payload is not None:
            for i in range(len(payload)):
                asset = ((WelcomeAssetBuilder()
                          .with_id(str(payload[i]["Id"]))
                          .with_sequence(payload[i]["Sequence"])
                    .with_content_type(payload[i]["ContentType"])
                    .with_content(decode(payload[i]["Content"])))
                    .build())

                welcome_assets.append(asset)
            self.__welcome_model.contents = welcome_assets
        else:
            self.__welcome_model.contents = []

    @property
    def welcome_asset_model(self) -> WelcomeAssetModel:
        return self.__welcome_model
