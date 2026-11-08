import re

from PyQt5 import QtWidgets, QtGui, QtCore
from PyQt5.QtCore import pyqtSlot
from PyQt5.QtWidgets import QTextEdit

from controller.services.session.session_factory import SessionFactory
from controller.welcome_controller import WelcomeController
from utils.welcome_placeholders import image_bytes
from view.custom_ui_components.custom_ui_controls.compact_layout import compact_layout


INLINE_IMAGE = re.compile(
    r"""(src\s*=\s*["'])(data:image/[\w.+-]+;base64,[^"']+)(["'])""", re.IGNORECASE)


def prepare_welcome(assets):
    images = {}
    sources = {}

    def replace(match):
        source = match.group(2)
        if source not in sources:
            data = QtCore.QByteArray(image_bytes(source))
            buffer = QtCore.QBuffer(data)
            buffer.open(QtCore.QIODevice.ReadOnly)
            reader = QtGui.QImageReader(buffer)
            size = reader.size()
            if size.isValid() and (size.width() > 1600 or size.height() > 1200):
                reader.setScaledSize(size.scaled(1600, 1200, QtCore.Qt.KeepAspectRatio))
            image = reader.read()
            if image.isNull():
                raise ValueError("Unable to render welcome image: " + reader.errorString())
            url = f"subspace-welcome:/image-{len(images)}"
            sources[source] = url
            images[url] = image
        return match.group(1) + sources[source] + match.group(3)

    content = "".join(asset.content for asset in sorted(assets, key=lambda asset: asset.sequence))
    return INLINE_IMAGE.sub(replace, content), images


class WelcomeRenderWorker(QtCore.QThread):
    prepared = QtCore.pyqtSignal(object)
    failed = QtCore.pyqtSignal(str)

    def __init__(self, assets, parent):
        super().__init__(parent)
        self.assets = assets

    def run(self):
        try:
            self.prepared.emit(prepare_welcome(self.assets))
        except (ValueError, TypeError, RuntimeError) as error:
            self.failed.emit(str(error))


"""
A handy tool to use is figlet.  brew install figlet, if you don't have already.  Figlet -f bulbhead "message" 
Fonts can be found here:  ls -al /usr/local/share/figlet/fonts/
"""


class WelcomeWidget(QtWidgets.QWidget):

    def __init__(self, session_id: str, welcome_controller: WelcomeController, parent):
        super().__init__(parent=parent)
        self.__session_id = session_id
        self.__welcome_controller = welcome_controller
        self.render_worker = None
        self.pending_assets = None
        self.__saved_scroll_position = 0

        # content should be sent as HTML vv
        self.remote_content_window = QTextEdit(self)
        self.remote_content_window.setReadOnly(True)
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.remote_content_window)
        compact_layout(self)

        session = SessionFactory.instance().get_session(session_id)
        welcome_controller.register_session(session)
        session.remote_system_connected.connect(self.reset_scroll_position)
        session.welcome_asset_model.welcome_asset_model_changed.connect(self.welcome_assets_changed)
        QtWidgets.QApplication.instance().aboutToQuit.connect(self.wait_for_render)

    @pyqtSlot()
    def reset_scroll_position(self):
        self.__saved_scroll_position = 0
        self.remote_content_window.verticalScrollBar().setValue(0)

    @pyqtSlot()
    def welcome_assets_changed(self):
        session = SessionFactory.instance().get_session(self.__session_id)
        if session is None:
            return
        self.pending_assets = session.welcome_asset_model.contents
        if self.render_worker is None:
            self.start_render()

    def start_render(self):
        assets = self.pending_assets
        self.pending_assets = None
        if not any(INLINE_IMAGE.search(asset.content) for asset in assets):
            self.show_prepared(prepare_welcome(assets))
            return
        worker = WelcomeRenderWorker(assets, self)
        self.render_worker = worker
        worker.prepared.connect(self.show_prepared)
        worker.failed.connect(self.render_failed)
        worker.finished.connect(self.render_finished)
        worker.start()

    def show_prepared(self, prepared):
        if self.pending_assets is not None:
            return
        content, images = prepared
        scroll_bar = self.remote_content_window.verticalScrollBar()
        self.__saved_scroll_position = scroll_bar.value()
        document = QtGui.QTextDocument(self.remote_content_window)
        for url, image in images.items():
            document.addResource(QtGui.QTextDocument.ImageResource, QtCore.QUrl(url), image)
        self.remote_content_window.setDocument(document)
        self.remote_content_window.setText(content)
        QtCore.QTimer.singleShot(0, lambda: scroll_bar.setValue(self.__saved_scroll_position))

    def render_failed(self, error):
        message = "Unable to render welcome content: " + error
        print(message)
        self.remote_content_window.setPlainText(message)

    def render_finished(self):
        self.render_worker.deleteLater()
        self.render_worker = None
        if self.pending_assets is not None:
            self.start_render()

    def wait_for_render(self):
        if self.render_worker is not None:
            self.render_worker.wait()

    def showEvent(self, event):
        super().showEvent(event)
        try:
            self.__welcome_controller.get_all_welcome_assets(self.__session_id)
        except (OSError, RuntimeError) as error:
            message = "Unable to load welcome content: {}".format(error)
            print(message)
            self.remote_content_window.setPlainText(message)
