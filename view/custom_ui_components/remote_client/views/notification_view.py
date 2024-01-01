from controller.client_controller import ClientController
from controller.notification_controller import NotificationController
from view.custom_ui_components.notifications.notification_widget import NotificationsDash
from view.custom_ui_components.remote_client.views.base_view import BaseView


class NotificationView(BaseView):
    def __init__(self, session_id: str, notif_controller: NotificationController, client_controller: ClientController):
        super().__init__(session_id, client_controller)
        self._notif_controller = notif_controller

        # todo: as-is, the notification dash will only pull from current (local) system... is that true?  it should take it from the session.
        NotificationsDash(notif_controller, self)

