from PyQt5 import QtWidgets
from PyQt5.QtCore import pyqtSlot
from PyQt5.QtWidgets import QTextEdit

from controller.services.session.session_factory import SessionFactory
from controller.welcome_controller import WelcomeController


class WelcomeWidget(QtWidgets.QWidget):

    def __init__(self, session_id: str, welcome_controller: WelcomeController, parent):
        super().__init__(parent=parent)
        self.__session_id = session_id
        self.__welcome_controller = welcome_controller

        # content should be sent as HTML vv
        self.remote_content_window = QTextEdit(self)
        self.remote_content_window.setReadOnly(True)
        self.remote_content_window.setMinimumSize(1100, 600)  # REMOTE CONTENT GOES IN NYAH!  Welcome stuff, that is.

        (SessionFactory.instance().get_session(session_id).welcome_asset_model.
         welcome_asset_model_changed.connect(self.welcome_assets_changed))

        # fixme: vv this is happening before we've been connected... it must happen after we get all of the available services.
        welcome_controller.get_all_welcome_assets(self.__session_id)

    @pyqtSlot()
    def welcome_assets_changed(self):
        welcome_assets = SessionFactory.instance().get_session(self.__session_id).welcome_asset_model.contents
        self.remote_content_window.clear()
        self.remote_content_window.setText(welcome_assets[0].Content)
