from controller.AdminController import AdminController
from controller.EventController import EventController
from controller.MainController import MainController
from controller.NotificationController import NotificationController
from controller.services.NotificationService import NotificationService
from controller.services.messaging.Protocol import Protocol
from controller.services.NetworkService import NetworkService
from controller.services.PropertiesService import PropertiesService


class ApplicationContext:

    def __init__(self, use_encryption=False):
        self.__protocol = Protocol(use_encryption=use_encryption)
        self.__services = dict()
        self.__controllers = dict()

        network_service = NetworkService(self.__protocol)
        properties_service = PropertiesService(network_service)
        notif_service = NotificationService(network_service)

        self.__controllers["main_controller"] = MainController(network_service)
        self.__controllers["event_controller"] = EventController(network_service)
        self.__controllers["admin_controller"] = AdminController(properties_service)
        self.__controllers["notification_controller"] = NotificationController(notif_service)
        self.__services["network_service"] = network_service
        self.__services["properties_service"] = properties_service

    def get_service(self, name):
        return self.__services[name]

    def get_controller(self, name):
        return self.__controllers[name]

    def close(self):
        self.__services["network_service"].close()
