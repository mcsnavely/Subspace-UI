import json
from unittest.mock import Mock

from controller.messaging_controller import MessagingController


def test_topic_added_requests_topics_again():
    service = Mock()
    service.network = Mock()
    controller = MessagingController(service)

    response = json.dumps({"requestId": "session-1"})
    controller.topic_added(response)

    service.get_all_message_topics.assert_called_once_with("session-1")


def test_topic_deleted_requests_topics_again():
    service = Mock()
    service.network = Mock()
    controller = MessagingController(service)

    controller.topic_deleted('{"requestId":"session-1"}')

    service.get_all_message_topics.assert_called_once_with("session-1")


def test_topic_updated_requests_topics_again():
    service = Mock()
    service.network = Mock()
    controller = MessagingController(service)

    controller.topic_updated('{"requestId":"session-1"}')

    service.get_all_message_topics.assert_called_once_with("session-1")