from tests.BaseServerTestWithUi import BaseServerTestWithUi
from view.custom_ui_components.notification_widget import NotificationsDash


class TestNotificationWidget(BaseServerTestWithUi):

    def test_show_dashboard(self, qtbot):
        widget = NotificationsDash(None)
        qtbot.addWidget(widget)
        widget.show()

        qtbot.wait(5000)
