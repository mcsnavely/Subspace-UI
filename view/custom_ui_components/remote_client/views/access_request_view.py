from controller.access_request_controller import AccessRequestController
from controller.client_controller import ClientController
from view.custom_ui_components.access_request.access_request_widget import AccessRequestWindow
from view.custom_ui_components.remote_client.views.base_view import BaseView


class AccessRequestView(BaseView):
    def __init__(self, session_id: str, access_request_controller: AccessRequestController, client_controller: ClientController):
        super().__init__(session_id, client_controller)
        self.access_request_form = None
        self._access_request_controller = access_request_controller

        self._access_request_controller.registration_form_model.registration_form_received.connect(
            self.registration_form_received)
        self._access_request_controller.request_access()

    def registration_form_received(self):
        form_dict = self._access_request_controller.registration_form_model.contents
        # todo: as-is, the access request window will only pull from current (local) system... is that true?  it should take it from the session.
        AccessRequestWindow(self._access_request_controller, form_dict, parent=self)

# well this is interesting.  This is the 2nd call to connect.  It seems only the first is honored, as the callback only
# goes to main control bar, which creates the form as a popup window and displays it.  I somehow need to untangle and
# get the separate listeners to work.  Also, the controller will need to keep the forms separate for each remote system.



