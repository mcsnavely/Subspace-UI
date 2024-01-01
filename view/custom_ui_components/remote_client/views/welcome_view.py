from PyQt5.QtWidgets import QTextEdit

from controller.client_controller import ClientController
from view.custom_ui_components.remote_client.views.base_view import BaseView


class WelcomeView(BaseView):
    def __init__(self, session_id: str, client_controller: ClientController):
        super().__init__(session_id, client_controller)

        # content should be sent as HTML vv
        self.remote_content_window = QTextEdit(self)
        self.remote_content_window.setReadOnly(True)
        self.remote_content_window.setMinimumSize(1100, 600)  # REMOTE CONTENT GOES IN NYAH!  Welcome stuff, that is.

        # set up listeners...
        # TODO:  THIS DOES NOT BELONG HERE!  The controller will listen, and the result will be sent as a signal in
        #   a yet-to-be-defined model.
        # self.session.network.add_message_listener(MessageMatcherBuilder(False)
        #                                           .having("targetAction", "WELCOME_RESPONSE")
        #                                           .build(),
        #                                           self.process_welcome_response)

