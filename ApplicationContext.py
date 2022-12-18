from controller.AdminController import AdminController
from controller.MainController import MainController
from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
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

        self.__controllers["main_controller"] = MainController(network_service)
        self.__controllers["admin_controller"] = AdminController(properties_service)


# -----

        network_service.add_message_listener(
            MessageMatcherBuilder(False).having("targetAction", "GET_GROUP_PROPERTIES").having("requestId", "plugins_1").build(),
            properties_service.received_plugins_response)

        network_service.add_message_listener(
            MessageMatcherBuilder(False).having("targetAction", "GET_GROUP_PROPERTIES").having("requestId", "roles_1").build(),
            properties_service.received_roles_response)

        self.__services["network_service"] = network_service
        self.__services["properties_service"] = properties_service

    def get_service(self, name):
        return self.__services[name]

    def get_controller(self, name):
        return self.__controllers[name]

    def close(self):
        self.__services["network_service"].close()

