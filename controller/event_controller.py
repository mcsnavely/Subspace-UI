# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import json

from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from utils.utilities import decode_and_parse


class EventController:

    EVENT_TYPE = 0
    CALLBACK = 1

    def __init__(self, network):
        self.__network = network
        self.__event_listeners = []

        self.__network.add_message_listener(
            MessageMatcherBuilder(False)
            .having("processingKey", "no_reply")
            .having("originator", "EventComponent")
            .having("targetAction", "send")
            .build(),
            self.received_event)

    def add_event_listener(self, event_type, listener_callback):
        self.__event_listeners.append((event_type, listener_callback))

    def received_event(self, event):
        event = event.decode("utf-8")

        resp = json.loads(event)
        payload = resp["payload"]
        payload = decode_and_parse(payload)

        for event_type_listener in self.__event_listeners:
            if event_type_listener[EventController.EVENT_TYPE] == payload["eventType"]:
                event_type_listener[EventController.CALLBACK](payload)



