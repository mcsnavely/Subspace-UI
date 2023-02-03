import base64
import json

from PyQt5 import QtGui
from pytestqt.qt_compat import qt_api

from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from tests.base_server_test_with_ui import BaseServerTestWithUi
from tests.view.view_data import NOTIFICATION_EVENT_2, NOTIFICATION_EVENT_3
from view.custom_ui_components.network_message_viewer import NetworkMessageViewer


class TestNotificationWidget():

    def test_message_browse(self):
        viewer = NetworkMessageViewer()
        viewer.show()
        #qtbot.wait(15000)
