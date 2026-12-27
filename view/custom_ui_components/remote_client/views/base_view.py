from PyQt6 import QtWidgets

from controller.client_controller import ClientController
from controller.services.session.session_factory import SessionFactory


class BaseView(QtWidgets.QWidget):
    def __init__(self, session_id: str, client_controller: ClientController):
        super().__init__()
        self._session_id = session_id
        self._client_controller = client_controller
        self.session = SessionFactory.instance().get_session(session_id)

