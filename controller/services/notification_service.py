# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import json

from controller.services.base_service import BaseService
from controller.services.messaging.MessageCreator import MessageCreator
from controller.services.session.session_factory import SessionFactory


class NotificationService(BaseService):

    def __init__(self, network):
        super().__init__(network)

    def send_notification(self, session_id, request_id, recipients, subject, message):
        session = SessionFactory.instance().get_session(session_id)
        if session is None:
            raise RuntimeError("Cannot send a notification for an inactive session")
        payload = json.dumps({
            "id": 0, "fromUserId": int(session.user_id), "toUserId": recipients[0],
            "additionalRecipients": recipients[1:], "subject": subject, "message": message, "unread": True})
        session.network.send_bytes(MessageCreator.create_socket_message(
            request_id, "NotificationComponent", "CREATE_NOTIFICATION", payload))

    def request_recipients(self, session_id, request_id):
        session = SessionFactory.instance().get_session(session_id)
        if session is None:
            raise RuntimeError("Cannot load recipients for an inactive session")
        session.network.send_bytes(MessageCreator.create_socket_message(
            request_id, "AdminComponent", "GET_ALL_USERS_WITH_STATUS", ""))

    def send_mark_notification(self, session_id: str, notif_id, to_user_id: str, unread: bool) -> None:
        if unread:
            unread = "true"
        else:
            unread = "false"

        payload = '{"id":'+str(notif_id)+',"toUserId":'+to_user_id+',"unread":'+unread+'}'
        mark_notif_message = \
            MessageCreator.create_socket_message(session_id, "NotificationComponent", "MARK_NOTIFICATION", payload)
        SessionFactory.instance().get_session(session_id).network.send_bytes(mark_notif_message)

    def send_request_notifications(self, session_id: str, user_id: str) -> None:
        payload = '{ "toUserId": '+user_id+' }'
        get_notif_message = \
            MessageCreator.create_socket_message(session_id, "NotificationComponent", "GET_NOTIFICATIONS_FOR_USER", payload)
        SessionFactory.instance().get_session(session_id).network.send_bytes(get_notif_message)

    def send_delete_notifications(self, session_id: str, notif_id, user_id: str) -> None:
        payload = '{"id":'+str(notif_id)+',"toUserId":'+user_id+'}'

        delete_notif_message = \
            MessageCreator.create_socket_message(session_id, "NotificationComponent", "DELETE_USER_NOTIFICATION", payload)
        SessionFactory.instance().get_session(session_id).network.send_bytes(delete_notif_message)

    def send_request_access(self, session_id: str):
        access_request_message = \
            MessageCreator.create_socket_message(session_id, "AdminComponent", "REQUEST_REGISTRATION_FORM", "")
        SessionFactory.instance().get_session(session_id).network.send_bytes(access_request_message)

    def send_access_notification_reviewed(self, session_id: str, notif_id, first_name, last_name, email, is_approved,
                                          request_id):
        payload = '{"notificationId":'+str(notif_id)+', "form":{"fields":['
        payload += '{"name": "First Name", "value": "'+first_name+'"},'
        payload += '{"name": "Last Name", "value": "'+last_name+'"},'
        payload += '{"name": "eMail Address", "value": "'+email+'"}'
        payload += ']}}'

        action = "REGISTRATION_ACCEPTED"
        if not is_approved:
            action = "REGISTRATION_REJECTED"
        form_message = MessageCreator.create_socket_message(request_id, "AdminComponent", action, payload)
        SessionFactory.instance().get_session(session_id).network.send_bytes(form_message)

