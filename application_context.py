# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from controller.access_request_controller import AccessRequestController
from controller.admin_controller import AdminController
from controller.client_controller import ClientController
from controller.chat_controller import ChatController
from controller.event_controller import EventController
from controller.main_controller import MainController
from controller.messaging_controller import MessagingController
from controller.notification_controller import NotificationController
from controller.services.access_request_service import AccessRequestService
from controller.services.client_service import ClientService
from controller.services.chat_service import ChatService
from controller.services.messaging_service import MessagingService
from controller.services.notification_service import NotificationService
from controller.services.properties_service import PropertiesService
from controller.services.files_service import FilesService
from controller.services.session.session_factory import SessionFactory
from controller.services.welcome_service import WelcomeService
from controller.welcome_controller import WelcomeController
from config import load_config
from tools.network_message_container import MessageContainer
from PyQt6.QtWidgets import QApplication
from utils.button_visibility import install_button_visibility
from plugins.runtime import PluginRuntime


class ApplicationContext:

    def __init__(self, use_encryption=None, host=None, port=None, config=None):
        app = QApplication.instance()
        if app is not None:
            install_button_visibility(app)
        config = config or load_config()
        self.plugin_runtime = PluginRuntime(config.plugin_path)
        use_encryption = config.use_encryption if use_encryption is None else use_encryption
        host = config.host if host is None else host
        port = config.port if port is None else port

        self.__message_container = MessageContainer()
        self.__system_status_refresh_interval_ms = config.system_status_refresh_interval_seconds * 1000

        self.__services = dict()
        self.__controllers = dict()

        session_id = SessionFactory.instance().create_session(
            host, port, config.user_id, config.user_name, config.password, use_encryption, self.__message_container
        )
        local_session = SessionFactory.instance().get_session(session_id)
        self.__local_session = local_session

        local_network = local_session.network
        properties_service = PropertiesService(local_network)
        files_service = FilesService(local_network)
        notif_service = NotificationService(local_network)
        access_request_service = AccessRequestService(local_network)
        client_service = ClientService(local_network)
        messaging_service = MessagingService(local_network)
        chat_service = ChatService()
        welcome_service = WelcomeService(local_network)

        self.__controllers["main_controller"] = MainController(local_session, config.chat_room_retention_days)
        self.__controllers["event_controller"] = EventController(local_network)
        self.__controllers["admin_controller"] = AdminController(
            properties_service, files_service, self.plugin_runtime, local_session.available_services_model)
        self.__controllers["notification_controller"] = NotificationController(notif_service)
        self.__controllers["access_request_controller"] = AccessRequestController(access_request_service)
        self.__controllers["client_controller"] = ClientController(
            client_service, use_encryption, self.__message_container, self.plugin_runtime)
        self.__controllers["messaging_controller"] = MessagingController(
            messaging_service, config.message_poll_interval_seconds)
        self.__controllers["chat_controller"] = ChatController(chat_service)
        self.__controllers["welcome_controller"] = WelcomeController(welcome_service)

        self.__services["network_service"] = local_network
        self.__services["properties_service"] = properties_service
        self.__services["files_service"] = files_service
        self.__services["notification_service"] = notif_service
        self.__services["access_request_service"] = access_request_service
        self.__services["client_service"] = client_service
        self.__services["messaging_service"] = messaging_service
        self.__services["chat_service"] = chat_service

    def get_service(self, name):
        return self.__services[name]

    def get_controller(self, name):
        return self.__controllers[name]

    def get_local_session(self):
        return self.__local_session

    def close(self):
        self.__controllers["messaging_controller"].stop_polling()
        # Reset all sessions to avoid cross-test state leakage.
        SessionFactory.reset()

    @property
    def message_container(self):
        return self.__message_container

    @property
    def system_status_refresh_interval_ms(self):
        return self.__system_status_refresh_interval_ms
