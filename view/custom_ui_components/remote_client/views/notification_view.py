from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import QVBoxLayout

from controller.client_controller import ClientController
from controller.notification_controller import NotificationController
from view.custom_ui_components.notifications.notification_widget import NotificationsDash
from view.custom_ui_components.remote_client.views.base_view import BaseView


class NotificationView(BaseView):
    chat_invite_join_requested = pyqtSignal(str, str, str)
    chat_invite_ignore_requested = pyqtSignal(str, str, str)

    def __init__(self, session_id: str, notif_controller: NotificationController, client_controller: ClientController):
        super().__init__(session_id, client_controller)
        self._notif_controller = notif_controller

        session = self.session
        self._notif_controller.register_session(session)
        self.notifications_dash = NotificationsDash(
            session_id, notif_controller, self, show_chat_actions=True)
        self.notifications_dash.chat_invite_join_requested.connect(self.chat_invite_join_requested)
        self.notifications_dash.chat_invite_ignore_requested.connect(self.chat_invite_ignore_requested)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.notifications_dash)
