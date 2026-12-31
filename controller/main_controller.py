# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import json
from datetime import datetime, timezone
from uuid import uuid4

from PyQt6.QtCore import QObject, QSettings, QTimer, Qt, pyqtSignal, pyqtSlot

from controller.services.messaging.MessageCreator import MessageCreator
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from model.system_status_model import SystemStatusModel
from utils.utilities import decode_and_parse, decode_error_text


class MainController(QObject):
    compact_completed = pyqtSignal(bool, str)
    compact_response = pyqtSignal(object)

    def __init__(self, local_session, chat_room_retention_days=30, settings=None):
        super().__init__()
        if type(chat_room_retention_days) is not int or not 1 <= chat_room_retention_days <= 36500:
            raise ValueError("chat_room_retention_days must be between 1 and 36500")
        self.__local_session = local_session
        self.chat_room_retention_days = chat_room_retention_days
        self.__settings = settings if settings is not None else QSettings(
            QSettings.defaultFormat(), QSettings.Scope.UserScope, "SubSpace", "Maintenance")
        self.__last_compact_key = "last_compact/{}:{}".format(local_session.address, local_session.port)
        self.__compact_request = None
        self.__compact_timer = QTimer(self)
        self.__compact_timer.setSingleShot(True)
        self.__compact_timer.setInterval(60000)
        self.__compact_timer.timeout.connect(self.compact_timed_out)
        self.compact_response.connect(self.received_compact_response, Qt.ConnectionType.QueuedConnection)
        local_session.network.add_message_listener(
            MessageMatcherBuilder(False).having("targetAction", "COMPACT_DATABASE").build(),
            self.compact_response.emit)
        local_session.network_status_model.network_status_model_changed.connect(self.compact_connection_changed)
        self.__system_status_model = SystemStatusModel()
        self.__local_session.network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("requestId", "system_status")
            .having("targetAction", "GET_SYSTEM_STATUS")
            .having("responseCode", "OK")
            .build(),
            self.received_system_status)

    @property
    def last_compact(self):
        return self.__settings.value(self.__last_compact_key, "", type=str)

    @property
    def compact_pending(self):
        return self.__compact_request is not None

    def compact_database(self):
        if self.compact_pending:
            return
        if not self.network_status_model.connected:
            self.compact_completed.emit(False, "Connect to the server before compacting.")
            return
        self.__compact_request = "compact_" + uuid4().hex
        message = MessageCreator.create_socket_message(
            self.__compact_request, "AdminComponent", "COMPACT_DATABASE",
            json.dumps({"chatRoomRetentionDays": self.chat_room_retention_days}))
        print("Starting database compact with retention {} days".format(self.chat_room_retention_days))
        self.__compact_timer.start()
        try:
            self.__local_session.network.send_bytes(message)
        except OSError as error:
            self.finish_compact(False, "Unable to send compact request: {}".format(error))

    @pyqtSlot(object)
    def received_compact_response(self, response):
        try:
            response = json.loads(response)
            if not isinstance(response, dict):
                raise ValueError("Expected a compact response object")
            if response.get("requestId") != self.__compact_request or not self.compact_pending:
                return
            if response.get("responseCode") != "OK":
                self.finish_compact(False, "Compact failed ({}): {}".format(
                    response.get("responseCode"), decode_error_text(response.get("payload"))))
                return
            result = decode_and_parse(response["payload"])
            deleted = result["deletedChatRooms"]
            if type(deleted) is not int or deleted < 0:
                raise ValueError("Invalid deleted chat room count")
        except (ValueError, TypeError, KeyError) as error:
            self.finish_compact(False, "Invalid compact response: {}".format(error))
            return
        previous = self.last_compact
        self.__settings.setValue(self.__last_compact_key, datetime.now(timezone.utc).isoformat(timespec="seconds"))
        self.__settings.sync()
        if self.__settings.status() != QSettings.Status.NoError:
            self.__settings.setValue(self.__last_compact_key, previous)
            self.finish_compact(False, "Server cleanup succeeded, but the local last-run timestamp could not be saved.")
            return
        self.finish_compact(True, "Compact completed: {} chat rooms removed.".format(deleted))
        self.request_system_status()

    def finish_compact(self, success, message):
        self.__compact_timer.stop()
        self.__compact_request = None
        self.compact_completed.emit(success, message)

    def compact_timed_out(self):
        self.finish_compact(False, "No compact confirmation received. Server outcome is unknown; last-run time unchanged.")

    def compact_connection_changed(self, *_):
        if self.compact_pending and not self.network_status_model.connected:
            self.finish_compact(False, "Disconnected during compact. Server outcome is unknown; last-run time unchanged.")

    def connect_to_subspace(self):
        self.__local_session.connect()

    def request_system_status(self):
        message = MessageCreator.create_socket_message(
            "system_status", "AdminComponent", "GET_SYSTEM_STATUS", "")
        try:
            self.__local_session.network.send_bytes(message)
        except OSError:
            print("System status refresh failed; restart the UI to reconnect.")
            self.__local_session.network_status_model.connected = False

    def received_system_status(self, response):
        response = json.loads(response)
        self.__system_status_model.contents = decode_and_parse(response["payload"])

    @property
    def server_version(self):
        return self.__local_session.server_version

    @property
    def network_status_model(self):
        return self.__local_session.network_status_model

    @property
    def system_status_model(self):
        return self.__system_status_model
