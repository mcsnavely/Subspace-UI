from PyQt6.QtWidgets import QVBoxLayout

from controller.client_controller import ClientController
from controller.welcome_controller import WelcomeController
from view.custom_ui_components.remote_client.views.base_view import BaseView
from view.custom_ui_components.welcome.welcome_widget import WelcomeWidget


class WelcomeView(BaseView):
    def __init__(self, session_id: str, welcome_controller: WelcomeController, client_controller: ClientController):
        super().__init__(session_id, client_controller)

        self.welcome_view = WelcomeWidget(session_id, welcome_controller, self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.welcome_view)
