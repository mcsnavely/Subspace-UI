from messaging.MessageMatcher import MessageMatcherBuilder
from messaging.Protocol import Protocol
from services.NetworkService import NetworkService
from services.PropertiesService import PropertiesService


class ApplicationRegistry:
    __instance = None

    def __init__(self, use_encryption=False):
        self.__services = dict()
        ApplicationRegistry.__instance = self
        self.__protocol = Protocol(use_encryption=use_encryption)

        network_service = NetworkService(self.__protocol)
        properties_service = PropertiesService(network_service)

        network_service.add_message_listener(
            MessageMatcherBuilder(False).having("targetAction", "LOGON").build(),
            network_service.received_logon_response)

        network_service.add_message_listener(
            MessageMatcherBuilder(False).having("targetAction", "GET_GROUP_PROPERTIES").having("requestId", "plugins_1").build(),
            properties_service.received_plugins_response)

        network_service.add_message_listener(
            MessageMatcherBuilder(False).having("targetAction", "GET_GROUP_PROPERTIES").having("requestId", "roles_1").build(),
            properties_service.received_roles_response)

        self.__services["network_service"] = network_service
        self.__services["properties_service"] = properties_service

    @staticmethod
    def get_instance():
        return ApplicationRegistry.__instance

    def get_service(self, name):
        return self.__services[name]

    def reset(self):
        self.__protocol = None
        self.__services.clear()
        self.__services = None
        ApplicationRegistry.__instance = None

    def close(self):
        self.__services["network_service"].close()

