from controller.services.base_service import BaseService
from controller.services.messaging.MessageCreator import MessageCreator


class NotificationService(BaseService):

    def __init__(self, network):
        super().__init__(network)

    def send_mark_notification(self, notif_id, to_user_id, unread):
        if unread:
            unread = "true"
        else:
            unread = "false"

        payload = '{"Notifications":[{"Id":'+str(notif_id)+',"ToUserId":'+to_user_id+',"Unread":'+unread+'}]}'
        mark_notif_message = \
            MessageCreator.create_socket_message("mark_notif", "NotificationComponent", "MARK_NOTIFICATIONS", payload)
        self._network.send_bytes(mark_notif_message)

    def send_request_notifications(self, user_id):
        payload = '{ "ToUserId": '+user_id+' }'

        get_notif_message = \
            MessageCreator.create_socket_message("get_notif", "NotificationComponent", "GET_NOTIFICATIONS_FOR_USER", payload)
        self._network.send_bytes(get_notif_message)

    def send_delete_notifications(self, notif_id, user_id):
        payload = '{"Id":'+str(notif_id)+',"ToUserId":'+user_id+'}'

        delete_notif_message = \
            MessageCreator.create_socket_message("delete_notif", "NotificationComponent", "DELETE_USER_NOTIFICATION", payload)
        self._network.send_bytes(delete_notif_message)

    def send_request_access(self):
        access_request_message = \
            MessageCreator.create_socket_message("delete_notif", "AdminComponent", "REQUEST_REGISTRATION_FORM", "")
        self._network.send_bytes(access_request_message)

    def send_access_notification_reviewed(self, notif_id, first_name, last_name, email, is_approved):
        payload = '{"NotificationId":'+str(notif_id)+', "Form":{"Fields":['
        payload += '{"Name": "First Name", "Value": "'+first_name+'"},'
        payload += '{"Name": "Last Name", "Value": "'+last_name+'"},'
        payload += '{"Name": "eMail Address", "Value": "'+email+'"}'
        payload += ']}}'

        action = "REGISTRATION_ACCEPTED"
        if not is_approved:
            action = "REGISTRATION_REJECTED"
        form_message = MessageCreator.create_socket_message("submit_access_request", "AdminComponent", action, payload)
        self._network.send_bytes(form_message)


