from PyQt5 import QtWidgets

from controller.client_controller import ClientController


class BaseView(QtWidgets.QWidget):
    def __init__(self, session_id: str, client_controller: ClientController):
        super().__init__()
        self._session_id = session_id
        self._client_controller = client_controller
        self.session = self._client_controller.get_session(self._session_id)

