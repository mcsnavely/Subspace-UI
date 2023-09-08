from controller.access_request_controller import AccessRequestController
from controller.admin_controller import AdminController
from controller.client_controller import ClientController
from controller.event_controller import EventController
from controller.main_controller import MainController
from controller.notification_controller import NotificationController
from controller.services.access_request_service import AccessRequestService
from controller.services.client_service import ClientService
from controller.services.notification_service import NotificationService
from controller.services.messaging.Protocol import Protocol
from controller.services.network_service import NetworkService
from controller.services.properties_service import PropertiesService
from tools.network_message_container import MessageContainer


class ApplicationContext:

    def __init__(self, use_encryption=False):
        self.__message_container = MessageContainer()
        self.__protocol = Protocol(use_encryption=use_encryption, message_container=self.__message_container)
        self.__services = dict()
        self.__controllers = dict()

        network_service = NetworkService(self.__protocol)
        properties_service = PropertiesService(network_service)
        notif_service = NotificationService(network_service)
        access_request_service = AccessRequestService(network_service)
        client_service = ClientService(network_service)

        self.__controllers["main_controller"] = MainController(network_service)
        self.__controllers["event_controller"] = EventController(network_service)
        self.__controllers["admin_controller"] = AdminController(properties_service)
        self.__controllers["notification_controller"] = NotificationController(notif_service)
        self.__controllers["access_request_controller"] = AccessRequestController(access_request_service)
        self.__controllers["client_controller"] = ClientController(client_service)

        self.__services["network_service"] = network_service
        self.__services["properties_service"] = properties_service
        self.__services["notification_service"] = notif_service
        self.__services["access_request_service"] = access_request_service
        self.__services["client_service"] = client_service

    def get_service(self, name):
        return self.__services[name]

    def get_controller(self, name):
        return self.__controllers[name]

    def close(self):
        self.__services["network_service"].close()

    @property
    def message_container(self):
        return self.__message_container

