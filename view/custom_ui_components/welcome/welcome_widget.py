from PyQt5 import QtWidgets
from PyQt5.QtCore import pyqtSlot
from PyQt5.QtWidgets import QTextEdit

from controller.services.session.session_factory import SessionFactory
from controller.welcome_controller import WelcomeController


"""
A handy tool to use is figlet.  brew install figlet, if you don't have already.  Figlet -f bulbhead "message" 
Fonts can be found here:  ls -al /usr/local/share/figlet/fonts/
"""


class WelcomeWidget(QtWidgets.QWidget):

    def __init__(self, session_id: str, welcome_controller: WelcomeController, parent):
        super().__init__(parent=parent)
        self.__session_id = session_id
        self.__welcome_controller = welcome_controller

        # content should be sent as HTML vv
        self.remote_content_window = QTextEdit(self)
        self.remote_content_window.setReadOnly(True)
        self.remote_content_window.setMinimumSize(200, 120)
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.remote_content_window)

        session = SessionFactory.instance().get_session(session_id)
        welcome_controller.register_session(session)
        session.welcome_asset_model.welcome_asset_model_changed.connect(self.welcome_assets_changed)

    @pyqtSlot()
    def welcome_assets_changed(self):
        session = SessionFactory.instance().get_session(self.__session_id)
        if session is None:
            return
        welcome_assets = session.welcome_asset_model.contents
        self.remote_content_window.clear()

        welcome_assets.sort(key=lambda _asset: _asset.sequence)
        complete_welcome_message = ""
        for asset in welcome_assets:
            complete_welcome_message += asset.content

        self.remote_content_window.setText(complete_welcome_message)

    def showEvent(self, event):
        super().showEvent(event)
        try:
            self.__welcome_controller.get_all_welcome_assets(self.__session_id)
        except (OSError, RuntimeError) as error:
            message = "Unable to load welcome content: {}".format(error)
            print(message)
            self.remote_content_window.setPlainText(message)
