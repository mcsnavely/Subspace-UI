# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json
from unittest.mock import Mock

from controller.services.messaging_service import MessagingService


def test_add_message_topic_sends_message_board_payload(monkeypatch):
    network = Mock()
    session = Mock(network=network)
    session_factory = Mock()
    session_factory.get_session.return_value = session

    monkeypatch.setattr(
        "controller.services.messaging_service.SessionFactory.instance",
        Mock(return_value=session_factory))

    MessagingService(network).add_message_topic("session-1", "General Chat")

    message = json.loads(network.send_bytes.call_args.args[0].decode("utf-8"))
    assert message["requestId"] == "session-1"
    assert message["targetKey"] == "MessageBoardComponent"
    assert message["targetAction"] == "ADD_TOPIC"
    assert json.loads(base64.b64decode(message["payload"])) == {
        "topics": [{"name": "General Chat"}]
    }


def test_remove_message_topic_sends_topic_id(monkeypatch):
    network = Mock()
    session = Mock(network=network)
    session_factory = Mock()
    session_factory.get_session.return_value = session

    monkeypatch.setattr(
        "controller.services.messaging_service.SessionFactory.instance",
        Mock(return_value=session_factory))

    MessagingService(network).remove_message_topic("session-1", "42")

    message = json.loads(network.send_bytes.call_args.args[0].decode("utf-8"))
    assert message["targetKey"] == "MessageBoardComponent"
    assert message["targetAction"] == "DELETE_TOPIC"
    assert json.loads(base64.b64decode(message["payload"])) == {
        "topics": [{"id": 42}]
    }


def test_update_message_topic_sends_topic_id_and_name(monkeypatch):
    network = Mock()
    session = Mock(network=network)
    session_factory = Mock()
    session_factory.get_session.return_value = session

    monkeypatch.setattr(
        "controller.services.messaging_service.SessionFactory.instance",
        Mock(return_value=session_factory))

    MessagingService(network).update_message_topic("session-1", "42", "Updated Name")

    message = json.loads(network.send_bytes.call_args.args[0].decode("utf-8"))
    assert message["targetKey"] == "MessageBoardComponent"
    assert message["targetAction"] == "UPDATE_TOPIC"
    assert json.loads(base64.b64decode(message["payload"])) == {
        "topics": [{"id": 42, "name": "Updated Name"}]
    }


def test_add_message_sends_selected_topic_payload(monkeypatch):
    network = Mock()
    session = Mock(network=network)
    session_factory = Mock()
    session_factory.get_session.return_value = session

    monkeypatch.setattr(
        "controller.services.messaging_service.SessionFactory.instance",
        Mock(return_value=session_factory))

    MessagingService(network).add_message(
        "session-1", "42", "8", "Hello", "Body text", ["8", "23"])

    message = json.loads(network.send_bytes.call_args.args[0].decode("utf-8"))
    assert message["targetKey"] == "MessageBoardComponent"
    assert message["targetAction"] == "ADD_MESSAGE"
    assert json.loads(base64.b64decode(message["payload"])) == {
        "topicId": 42,
        "messages": [{
            "id": 0,
            "private": False,
            "authorUserId": 8,
            "title": "Hello",
            "body": "Body text",
            "recipientIds": ["8", "23"]
        }]
    }


def test_add_reply_message_sends_original_thread_id(monkeypatch):
    network = Mock()
    session_factory = Mock()
    session_factory.get_session.return_value = Mock(network=network)
    monkeypatch.setattr(
        "controller.services.messaging_service.SessionFactory.instance",
        Mock(return_value=session_factory))

    MessagingService(network).add_message(
        "session-1", "42", "8", "RE: Hello", ">>Body text", ["24"], thread_id="7")

    message = json.loads(network.send_bytes.call_args.args[0].decode("utf-8"))
    assert message["targetAction"] == "ADD_MESSAGE"
    assert json.loads(base64.b64decode(message["payload"])) == {
        "topicId": 42,
        "threadId": 7,
        "messages": [{
            "id": 0,
            "private": False,
            "authorUserId": 8,
            "title": "RE: Hello",
            "body": ">>Body text",
            "recipientIds": ["24"]
        }]
    }


def test_get_messages_by_topic_sends_topic_id(monkeypatch):
    network = Mock()
    session = Mock(network=network)
    session_factory = Mock()
    session_factory.get_session.return_value = session

    monkeypatch.setattr(
        "controller.services.messaging_service.SessionFactory.instance",
        Mock(return_value=session_factory))

    MessagingService(network).get_messages_by_topic("session-1", "42")

    message = json.loads(network.send_bytes.call_args.args[0].decode("utf-8"))
    assert message["targetAction"] == "GET_MESSAGES_BY_TOPIC"
    assert json.loads(base64.b64decode(message["payload"])) == {"topicId": 42}


def test_get_all_users_sends_empty_admin_request(monkeypatch):
    network = Mock()
    session = Mock(network=network)
    session_factory = Mock()
    session_factory.get_session.return_value = session
    monkeypatch.setattr(
        "controller.services.messaging_service.SessionFactory.instance",
        Mock(return_value=session_factory))

    MessagingService(network).get_all_users("session-1")

    message = json.loads(network.send_bytes.call_args.args[0].decode("utf-8"))
    assert message["requestId"] == "session-1"
    assert message["targetKey"] == "AdminComponent"
    assert message["targetAction"] == "GET_ALL_USERS"
    assert message["payload"] == ""


def test_update_message_sends_message_id_and_updated_fields(monkeypatch):
    network = Mock()
    session = Mock(network=network)
    session_factory = Mock()
    session_factory.get_session.return_value = session

    monkeypatch.setattr(
        "controller.services.messaging_service.SessionFactory.instance",
        Mock(return_value=session_factory))

    MessagingService(network).update_message(
        "session-1", "42", "7", "101", "8", "Updated title", "Updated body", ["8", "23"])

    message = json.loads(network.send_bytes.call_args.args[0].decode("utf-8"))
    assert message["targetKey"] == "MessageBoardComponent"
    assert message["targetAction"] == "UPDATE_MESSAGE"
    assert json.loads(base64.b64decode(message["payload"])) == {
        "topicId": 42,
        "threadId": 7,
        "messages": [{
            "id": 101,
            "private": False,
            "authorUserId": 8,
            "title": "Updated title",
            "body": "Updated body",
            "recipientIds": ["8", "23"]
        }]
    }


def test_delete_message_sends_topic_id_and_message_id(monkeypatch):
    network = Mock()
    session = Mock(network=network)
    session_factory = Mock()
    session_factory.get_session.return_value = session

    monkeypatch.setattr(
        "controller.services.messaging_service.SessionFactory.instance",
        Mock(return_value=session_factory))

    MessagingService(network).delete_message("session-1", "42", "101")

    message = json.loads(network.send_bytes.call_args.args[0].decode("utf-8"))
    assert message["requestId"] == "session-1"
    assert message["targetKey"] == "MessageBoardComponent"
    assert message["targetAction"] == "DELETE_MESSAGE"
    assert json.loads(base64.b64decode(message["payload"])) == {
        "topicId": 42,
        "messages": [{"id": 101}]
    }


def test_add_and_update_message_send_private_flag(monkeypatch):
    network = Mock()
    session = Mock(network=network)
    session_factory = Mock()
    session_factory.get_session.return_value = session
    monkeypatch.setattr(
        "controller.services.messaging_service.SessionFactory.instance",
        Mock(return_value=session_factory))
    service = MessagingService(network)

    service.add_message("session-1", "42", "8", "Hello", "Body text", ["8"], is_private=True)
    added = json.loads(network.send_bytes.call_args.args[0].decode("utf-8"))
    assert json.loads(base64.b64decode(added["payload"]))["messages"][0]["private"] is True

    service.update_message("session-1", "42", "7", "101", "8", "Title", "Body", ["8"], is_private=True)
    updated = json.loads(network.send_bytes.call_args.args[0].decode("utf-8"))
    assert updated["targetAction"] == "UPDATE_MESSAGE"
    assert json.loads(base64.b64decode(updated["payload"]))["messages"][0]["private"] is True
