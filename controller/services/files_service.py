import json

from controller.services.base_service import BaseService
from controller.services.messaging.MessageCreator import MessageCreator


class FilesService(BaseService):
    ACTIONS = (
        "SCAN_FILE_DIRECTORY",
        "GET_FILE_CONFIGURATION", "CREATE_FILE_CONFIGURATION", "UPDATE_FILE_CONFIGURATION",
        "DELETE_FILE_CONFIGURATION", "COMPACT_FILE_ENTRIES", "GET_FILE_ENTRIES", "GET_FILE_ENTRY",
        "CREATE_FILE_ENTRY", "UPDATE_FILE_ENTRY", "DELETE_FILE_ENTRY",
    )

    def send_action(self, request_id, action, payload=None):
        message = MessageCreator.create_socket_message(
            request_id, "FileComponent", action, "" if payload is None else json.dumps(payload))
        self._local_network.send_bytes(message)
