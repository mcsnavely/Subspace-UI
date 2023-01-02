import base64
import json

import pytest
from PyQt5.QtWidgets import qApp
from pytestqt.qt_compat import qt_api

from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from tests.BaseServerTestWithUi import BaseServerTestWithUi


class TestAdminWindow(BaseServerTestWithUi):
    SYSTEM_PROPS_RESPONSE = '{"Properties":[{"Id":1,"Name":"SystemName","GroupId":2,"GroupName":"system",' \
                            '"Value":"Electric Gypsy"},{"Id":2,"Name":"SystemDescription","GroupId":2,' \
                            '"GroupName":"system","Value":"De-Centralize!"},{"Id":3,"Name":"SystemInfo",' \
                            '"GroupId":2,"GroupName":"system","Value":"mac pro"},{"Id":4,"Name":"SubspaceVersion",' \
                            '"GroupId":2,"GroupName":"system","Value":"0.1.0 alpha, April 2022"},{"Id":5,' \
                            '"Name":"SystemBanner","GroupId":2,"GroupName":"system","Value":""},{"Id":6,' \
                            '"Name":"OwnerName","GroupId":2,"GroupName":"system","Value":"jane owner"},{"Id":15,' \
                            '"Name":"OwnerAvatar","GroupId":2,"GroupName":"system","Value":" "}]}'

    PLUGINS_RESPONSE = "{\"Properties\":[{\"Id\": 15, \"Name\": \"Super Chat\", \"GroupId\": 3, \"GroupName\": \"plugins\", " \
                       "\"Value\": \"eyJWZXJzaW9uIjogIjEuMCIsICJLZXkiOiAiYWJjMTIzIiwgIkRlc2NyaXB0aW9uIjogIkNoYXQgd2l0aCBhbnlvbmUifQo=\"}]}"

    ROLES_RESPONSE = "{\"Properties\": [{\"Id\": 9, \"Name\": \"SuperAdminRole\", \"GroupId\": 5, \"GroupName\": \"roles\", " \
                     "\"Value\": \"eyJJZCI6ICI5IiwgIk5hbWUiOiAiU3VwZXJBZG1pblJvbGUiLCAiRW5hYmxlZCI6IHRydWUsICJEYXRlQ3JlYXRlZCI6ICIiLCAiU3VwZXJBZG1pbiI6IHRydWUsICJWaWV3UHJvcHMiOiBmYWxzZSwgIkVkaXRQcm9wcyI6IGZhbHNlLCAiVmlld0ZlZWRzIjogZmFsc2UsICJTdWJzY3JpYmVGZWVkcyI6IGZhbHNlLCAiVmlld01lc3NhZ2VzIjogZmFsc2UsICJQb3N0TWVzc2FnZXMiOiBmYWxzZSwgIlVzZXJMb29rdXAiOiBmYWxzZSwgIkFsbFBsdWdpbnMiOiB0cnVlLCAiQ29ubmVjdFJlbW90ZWx5IjogdHJ1ZSwgIkxpbWl0Q29ublRpbWUiOiBmYWxzZSwgIk1pbnV0ZXNMaW1pdCI6ICIiLCAiTGltaXREYWlseUNvbm5zIjogZmFsc2UsICJNYXhEYWlseUNvbm5zIjogIiIsICJBY2Nlc3NpYmxlUGx1Z2lucyI6IFtdfQ==\"}, " \
                     "{\"Id\": 28, \"Name\": \"Guest\", \"GroupId\": 5, \"GroupName\": \"roles\", " \
                     "\"Value\": \"eyJJZCI6ICIyOCIsICJOYW1lIjogIkd1ZXN0IiwgIkVuYWJsZWQiOiB0cnVlLCAiRGF0ZUNyZWF0ZWQiOiAiMTIvMjIvMjAyMiwgMTk6Mzk6MDAiLCAiU3VwZXJBZG1pbiI6IGZhbHNlLCAiVmlld1Byb3BzIjogZmFsc2UsICJFZGl0UHJvcHMiOiBmYWxzZSwgIlZpZXdGZWVkcyI6IGZhbHNlLCAiU3Vic2NyaWJlRmVlZHMiOiBmYWxzZSwgIlZpZXdNZXNzYWdlcyI6IHRydWUsICJQb3N0TWVzc2FnZXMiOiB0cnVlLCAiVXNlckxvb2t1cCI6IHRydWUsICJBbGxQbHVnaW5zIjogZmFsc2UsICJDb25uZWN0UmVtb3RlbHkiOiB0cnVlLCAiTGltaXRDb25uVGltZSI6IGZhbHNlLCAiTWludXRlc0xpbWl0IjogIiIsICJMaW1pdERhaWx5Q29ubnMiOiBmYWxzZSwgIk1heERhaWx5Q29ubnMiOiAiIiwgIkFjY2Vzc2libGVQbHVnaW5zIjogWyIxNSJdfQ==\"}, " \
                     "{\"Id\": 29, \"Name\": \"Registered User\", \"GroupId\": 5, \"GroupName\": \"roles\", " \
                     "\"Value\": \"ICAgIHsiSWQiOiAiMjkiLCAiTmFtZSI6ICJSZWdpc3RlcmVkIFVzZXIiLCAiRW5hYmxlZCI6IHRydWUsICJEYXRlQ3JlYXRlZCI6ICIxMi8yMi8yMDIyLCAxOTo1Mzo0OSIsICJTdXBlckFkbWluIjogZmFsc2UsICJWaWV3UHJvcHMiOiBmYWxzZSwgIkVkaXRQcm9wcyI6IGZhbHNlLCAiVmlld0ZlZWRzIjogdHJ1ZSwgIlN1YnNjcmliZUZlZWRzIjogdHJ1ZSwgIlZpZXdNZXNzYWdlcyI6IHRydWUsICJQb3N0TWVzc2FnZXMiOiB0cnVlLCAiVXNlckxvb2t1cCI6IHRydWUsICJBbGxQbHVnaW5zIjogZmFsc2UsICJDb25uZWN0UmVtb3RlbHkiOiB0cnVlLCAiTGltaXRDb25uVGltZSI6IHRydWUsICJNaW51dGVzTGltaXQiOiAiNjAiLCAiTGltaXREYWlseUNvbm5zIjogdHJ1ZSwgIk1heERhaWx5Q29ubnMiOiAiMyIsICJBY2Nlc3NpYmxlUGx1Z2lucyI6IFsiMTUiXX0K\"}" \
                     "]}"

    USERS_RESPONSE = "{\"Properties\": [{\"Id\": 8, \"Name\": \"AdminGUI.User\", \"GroupId\": 4, \"GroupName\": \"users\", " \
                     "\"Value\": \"eyJJZCI6IiIsIkZpcnN0TmFtZSI6IkFkbWluR1VJIiwiTGFzdE5hbWUiOiJVc2VyIiwiUGFzc3dvcmRIYXNoIjoiSEl2K2o0QWRlWFJjUmpIUW4vODJ5Q3FqZjhUTTVQeVVab1BYc3phMk1EST0iLCJJcEFkZHJlc3MiOiIxMjcuMC4wLjE6NTM2NjEiLCJGaXJzdExvZ0luIjoiMTY3MDY4NzIwOSIsIkxhc3RMb2dJbiI6IjE2NzE4MzQyNzIiLCJFeGNsdWRlRnJvbUxvb2t1cCI6dHJ1ZSwiQmFubmVkIjpmYWxzZSwiQmxhY2tMaXN0ZWQiOmZhbHNlLCJBc3NpZ25lZFJvbGVJZHMiOlsiOSJdfQ==\"}, " \
                     "{\"Id\": 23, \"Name\": \"Test.User 3\", \"GroupId\": 4, \"GroupName\": \"users\", " \
                     "\"Value\": \"eyJJZCI6ICIiLCAiRmlyc3ROYW1lIjogIlRlc3QiLCAiTGFzdE5hbWUiOiAiVXNlciAzIiwgIlBhc3N3b3JkSGFzaCI6ICIiLCAiSXBBZGRyZXNzIjogIiIsICJGaXJzdExvZ0luIjogIiIsICJMYXN0TG9nSW4iOiAiIiwgIkV4Y2x1ZGVGcm9tTG9va3VwIjogdHJ1ZSwgIkJhbm5lZCI6IHRydWUsICJCbGFja0xpc3RlZCI6IHRydWUsICJBc3NpZ25lZFJvbGVJZHMiOiBbXX0=\"}, " \
                     "{\"Id\": 24, \"Name\": \"Test.User 4\", \"GroupId\": 4, \"GroupName\": \"users\", " \
                     "\"Value\": \"eyJJZCI6ICIiLCAiRmlyc3ROYW1lIjogIlRlc3QiLCAiTGFzdE5hbWUiOiAiVXNlciA0IiwgIlBhc3N3b3JkSGFzaCI6ICIiLCAiSXBBZGRyZXNzIjogIiIsICJGaXJzdExvZ0luIjogIiIsICJMYXN0TG9nSW4iOiAiIiwgIkV4Y2x1ZGVGcm9tTG9va3VwIjogdHJ1ZSwgIkJhbm5lZCI6IHRydWUsICJCbGFja0xpc3RlZCI6IHRydWUsICJBc3NpZ25lZFJvbGVJZHMiOiBbXX0=\"}, " \
                     "{\"Id\": 25, \"Name\": \"Test.User 5\", \"GroupId\": 4, \"GroupName\": \"users\", " \
                     "\"Value\": \"eyJJZCI6ICIiLCAiRmlyc3ROYW1lIjogIlRlc3QiLCAiTGFzdE5hbWUiOiAiVXNlciA1IiwgIlBhc3N3b3JkSGFzaCI6ICIiLCAiSXBBZGRyZXNzIjogIiIsICJGaXJzdExvZ0luIjogIiIsICJMYXN0TG9nSW4iOiAiIiwgIkV4Y2x1ZGVGcm9tTG9va3VwIjogdHJ1ZSwgIkJhbm5lZCI6IHRydWUsICJCbGFja0xpc3RlZCI6IHRydWUsICJBc3NpZ25lZFJvbGVJZHMiOiBbXX0=\"}, " \
                     "{\"Id\": 26, \"Name\": \"Test.User 6\", \"GroupId\": 4, \"GroupName\": \"users\", " \
                     "\"Value\": \"eyJJZCI6ICIiLCAiRmlyc3ROYW1lIjogIlRlc3QiLCAiTGFzdE5hbWUiOiAiVXNlciA2IiwgIlBhc3N3b3JkSGFzaCI6ICIiLCAiSXBBZGRyZXNzIjogIiIsICJGaXJzdExvZ0luIjogIiIsICJMYXN0TG9nSW4iOiAiIiwgIkV4Y2x1ZGVGcm9tTG9va3VwIjogdHJ1ZSwgIkJhbm5lZCI6IGZhbHNlLCAiQmxhY2tMaXN0ZWQiOiBmYWxzZSwgIkFzc2lnbmVkUm9sZUlkcyI6IFtdfQ==\"}, " \
                     "{\"Id\": 27, \"Name\": \"Test.User 7\", \"GroupId\": 4, \"GroupName\": \"users\", " \
                     "\"Value\": \"eyJJZCI6ICIyNyIsICJGaXJzdE5hbWUiOiAiVGVzdCIsICJMYXN0TmFtZSI6ICJVc2VyIDciLCAiUGFzc3dvcmRIYXNoIjogIiIsICJJcEFkZHJlc3MiOiAiIiwgIkZpcnN0TG9nSW4iOiAiIiwgIkxhc3RMb2dJbiI6ICIiLCAiRXhjbHVkZUZyb21Mb29rdXAiOiB0cnVlLCAiQmFubmVkIjogZmFsc2UsICJCbGFja0xpc3RlZCI6IGZhbHNlLCAiQXNzaWduZWRSb2xlSWRzIjogW119\"}" \
                     "]}"

    @staticmethod
    def connect_and_login(qtbot, main_window, widget, context):
        qtbot.addWidget(main_window)
        main_window.show()
        qtbot.mouseClick(widget.connect_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitSignal(context.get_controller("main_controller").network_status_model.network_status_model_changed)
        qtbot.waitForWindowShown(main_window)
        qApp.processEvents()

    @staticmethod
    def check_plugin(id=None, name=None, version=None, key=None, description=None, row=0, table_widget=None):
        if id is not None:
            assert table_widget.item(row, 0).text() == id
        if name is not None:
            assert table_widget.item(row, 1).text() == name
        if version is not None:
            assert table_widget.item(row, 2).text() == version
        if key is not None:
            assert table_widget.item(row, 3).text() == key
        if description is not None:
            assert table_widget.item(row, 4).text() == description

    @staticmethod
    def setup_matcher_response(server, action="", request_id="", response_code=0, payload=""):
        matcher_response_list = [
            (MessageMatcherBuilder(False).having("request_id", request_id).having("targetAction", action).build(),
             BaseServerTestWithUi.create_response_message(
                 request_id=request_id, target_action="GET_GROUP_PROPERTIES", payload=payload, response_code=response_code))]
        server.matcher_response = matcher_response_list

    @staticmethod
    def setup_server_and_login(server, qtbot, main_window, widget, context, action="", request_id="", response_code=0,
                               payload="", navigate_to_tab=None):
        TestAdminWindow.connect_and_login(qtbot, main_window, widget, context)
        assert widget.statusbar.currentMessage() == "Phase: connected"

        TestAdminWindow.setup_matcher_response(server, request_id=request_id, action=action, payload=payload,
                                               response_code=response_code)

        qtbot.mouseClick(widget.admin_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitForWindowShown(widget.admin_window)

        if navigate_to_tab is not None:
            widget.admin_window.tab_widget.setCurrentIndex(navigate_to_tab)

    @staticmethod
    def setup_server_and_all_listeners(server, qtbot, main_window, widget, context, tab_index=None):
        TestAdminWindow.connect_and_login(qtbot, main_window, widget, context)
        assert widget.statusbar.currentMessage() == "Phase: connected"

        matcher_response_list = [
            (MessageMatcherBuilder(False).having("request_id", "system").having("targetAction", "GET_GROUP_PROPERTIES").build(),
             BaseServerTestWithUi.create_response_message(
                 request_id="system", target_action="GET_GROUP_PROPERTIES", payload=TestAdminWindow.SYSTEM_PROPS_RESPONSE, response_code=0)),

            (MessageMatcherBuilder(False).having("request_id", "properties").having("targetAction", "GET_GROUP_PROPERTIES").build(),
             BaseServerTestWithUi.create_response_message(
                 request_id="properties", target_action="GET_GROUP_PROPERTIES", payload=TestAdminWindow.SYSTEM_PROPS_RESPONSE, response_code=0)),

            (MessageMatcherBuilder(False).having("request_id", "plugins").having("targetAction", "GET_GROUP_PROPERTIES").build(),
             BaseServerTestWithUi.create_response_message(
                 request_id="plugins", target_action="GET_GROUP_PROPERTIES", payload=TestAdminWindow.PLUGINS_RESPONSE, response_code=0)),

            (MessageMatcherBuilder(False).having("request_id", "roles").having("targetAction", "GET_GROUP_PROPERTIES").build(),
             BaseServerTestWithUi.create_response_message(
                 request_id="roles", target_action="GET_GROUP_PROPERTIES", payload=TestAdminWindow.ROLES_RESPONSE, response_code=0)),

            (MessageMatcherBuilder(False).having("request_id", "users").having("targetAction", "GET_GROUP_PROPERTIES").build(),
             BaseServerTestWithUi.create_response_message(
                 request_id="users", target_action="GET_GROUP_PROPERTIES", payload=TestAdminWindow.USERS_RESPONSE, response_code=0)),
        ]
        server.matcher_response = matcher_response_list

        qtbot.mouseClick(widget.admin_button, qt_api.QtCore.Qt.MouseButton.LeftButton, delay=1)
        qtbot.waitForWindowShown(widget.admin_window)

        if tab_index is not None:
            widget.admin_window.tab_widget.setCurrentIndex(tab_index)

    def test_admin_show(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.connect_and_login(qtbot, main_window, widget, context)
        assert widget.statusbar.currentMessage() == "Phase: connected"

        qtbot.mouseClick(widget.admin_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitForWindowShown(widget.admin_window)
        assert widget.admin_window is not None

    def test_system_props_populates_from_response(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="system", action="GET_GROUP_PROPERTIES",
                                               payload=TestAdminWindow.SYSTEM_PROPS_RESPONSE, navigate_to_tab=0)

        assert widget.admin_window is not None
        assert widget.admin_window.tab_widget.currentWidget().system_name_edit.toPlainText() == "Electric Gypsy"
        assert widget.admin_window.tab_widget.currentWidget().system_description_edit.toPlainText() == "De-Centralize!"
        assert widget.admin_window.tab_widget.currentWidget().system_info_edit.toPlainText() == "mac pro"
        assert widget.admin_window.tab_widget.currentWidget().version_text.text() == "0.1.0 alpha, April 2022"
        assert widget.admin_window.tab_widget.currentWidget().owner_name_edit.toPlainText() == "jane owner"

    def test_system_props_modify(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="system", action="GET_GROUP_PROPERTIES",
                                               payload=TestAdminWindow.SYSTEM_PROPS_RESPONSE, navigate_to_tab=0)

        widget.admin_window.tab_widget.currentWidget().system_name_edit.setPlainText("Blue Tile Lounge")
        widget.admin_window.tab_widget.currentWidget().system_description_edit.setPlainText("new description")
        widget.admin_window.tab_widget.currentWidget().system_info_edit.setPlainText("TRS-80")
        widget.admin_window.tab_widget.currentWidget().owner_name_edit.setPlainText("bare root")

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().system_info_submit_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qApp.processEvents()
        qtbot.wait(100)

        update_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                                  .having("targetAction", "SET_PROPERTIES_BY_ID")
                                                                  .build())

        assert len(update_messages) == 1
        update_message = json.loads(update_messages[0])
        update_payload = base64.b64decode(update_message["payload"])
        update_payload = update_payload.decode("utf-8")
        update_payload = json.loads(update_payload)

        assert len(update_payload["Properties"]) == 4
        assert "Blue Tile Lounge" in update_payload["Properties"][0]["Value"]
        assert "new description" in update_payload["Properties"][1]["Value"]
        assert "TRS-80" in update_payload["Properties"][2]["Value"]
        assert "bare root" in update_payload["Properties"][3]["Value"]

    def test_props_populate_from_response(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="properties", action="GET_GROUP_PROPERTIES",
                                               payload=TestAdminWindow.SYSTEM_PROPS_RESPONSE, navigate_to_tab=1)

        assert widget.admin_window.tab_widget.currentWidget().table_widget.item(0, 2).text() == "Electric Gypsy"
        assert widget.admin_window.tab_widget.currentWidget().table_widget.item(1, 2).text() == "De-Centralize!"
        assert widget.admin_window.tab_widget.currentWidget().table_widget.item(2, 2).text() == "mac pro"
        assert widget.admin_window.tab_widget.currentWidget().table_widget.item(3, 2).text() == "0.1.0 alpha, April 2022"
        assert widget.admin_window.tab_widget.currentWidget().table_widget.item(5, 2).text() == "jane owner"

    def test_props_modify(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="properties", action="GET_GROUP_PROPERTIES",
                                               payload=TestAdminWindow.SYSTEM_PROPS_RESPONSE, navigate_to_tab=1)

        item = widget.admin_window.tab_widget.currentWidget().table_widget.item(5, 2)
        rect = widget.admin_window.tab_widget.currentWidget().table_widget.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().table_widget.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())

        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().table_widget.viewport(), "x")

        item = widget.admin_window.tab_widget.currentWidget().table_widget.item(4, 2)
        rect = widget.admin_window.tab_widget.currentWidget().table_widget.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().table_widget.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())

        qApp.processEvents()
        qtbot.wait(100)
        update_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                                  .having("targetAction", "SET_PROPERTIES_BY_ID")
                                                                  .build())
        assert len(update_messages) > 0
        update_message = update_messages[0].decode("utf-8")
        update_message = json.loads(update_message)
        assert update_message["payload"] is not None
        payload = base64.b64decode(update_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["Properties"][0]["Value"] == "x"

    def test_props_delete(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="properties", action="GET_GROUP_PROPERTIES",
                                               payload=TestAdminWindow.SYSTEM_PROPS_RESPONSE, navigate_to_tab=1)

        item = widget.admin_window.tab_widget.currentWidget().table_widget.item(5, 2)
        rect = widget.admin_window.tab_widget.currentWidget().table_widget.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().table_widget.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().delete_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        qtbot.wait(100)
        delete_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                                  .having("targetAction", "DELETE_NAMED_PROPERTIES")
                                                                  .build())
        assert len(delete_messages) > 0
        delete_message = delete_messages[0].decode("utf-8")
        delete_message = json.loads(delete_message)
        assert delete_message["payload"] is not None
        payload = base64.b64decode(delete_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["Properties"][0]["Name"] == "OwnerName"

    def test_props_add_ok(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="properties", action="GET_GROUP_PROPERTIES",
                                               payload=TestAdminWindow.SYSTEM_PROPS_RESPONSE, navigate_to_tab=1)

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().add_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_property_dialog.name_input, "acme", delay=1)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_property_dialog.value_input,
                        "various explosives", delay=1)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().add_property_dialog.ok_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        qtbot.wait(100)
        add_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "CREATE_NAMED_PROPERTIES")
                                                               .build())
        assert len(add_messages) > 0
        add_message = add_messages[0].decode("utf-8")
        add_message = json.loads(add_message)
        assert add_message["payload"] is not None
        payload = base64.b64decode(add_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["Properties"][0]["Name"] == "acme"
        assert payload["Properties"][0]["Value"] == "various explosives"
        assert not widget.admin_window.tab_widget.currentWidget().add_property_dialog.isVisible()

    def test_props_add_cancel(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="properties", action="GET_GROUP_PROPERTIES",
                                               payload=TestAdminWindow.SYSTEM_PROPS_RESPONSE, navigate_to_tab=1)

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().add_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_property_dialog.name_input, "acme", delay=1)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_property_dialog.value_input,
                        "various explosives", delay=1)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().add_property_dialog.cancel_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        qtbot.wait(100)
        add_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "CREATE_NAMED_PROPERTIES")
                                                               .build())
        assert len(add_messages) == 0
        assert not widget.admin_window.tab_widget.currentWidget().add_property_dialog.isVisible()

    def test_plugins_populate_from_response(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="plugins", action="GET_GROUP_PROPERTIES",
                                               payload=TestAdminWindow.PLUGINS_RESPONSE, navigate_to_tab=2)

        TestAdminWindow.check_plugin(row=0, id="15",
                                     table_widget=widget.admin_window.tab_widget.currentWidget().plugins_table_widget,
                                     name="Super Chat", version="1.0", key="abc123", description="Chat with anyone")

    def test_plugins_modify_name(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="plugins", action="GET_GROUP_PROPERTIES",
                                               payload=TestAdminWindow.PLUGINS_RESPONSE, navigate_to_tab=2)

        item = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0, 1)
        rect = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(), "a")

        item = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0, 3)
        rect = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())

        qApp.processEvents()
        qtbot.wait(100)
        update_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                                  .having("targetAction", "SET_PROPERTIES_BY_ID")
                                                                  .build())

        assert len(update_messages) > 0
        update_message = update_messages[0].decode("utf-8")
        update_message = json.loads(update_message)
        assert update_message["payload"] is not None
        payload = base64.b64decode(update_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["Properties"][0]["Name"] == "a"
        TestAdminWindow.check_plugin(row=0, id="15",
                                     table_widget=widget.admin_window.tab_widget.currentWidget().plugins_table_widget,
                                     version="1.0", key="abc123", description="Chat with anyone")

    def test_plugins_modify_key(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="plugins", action="GET_GROUP_PROPERTIES",
                                               payload=TestAdminWindow.PLUGINS_RESPONSE, navigate_to_tab=2)

        item = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0, 3)
        rect = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(), "a")

        item = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0, 4)
        rect = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())

        qApp.processEvents()
        qtbot.wait(100)
        update_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                                  .having("targetAction", "SET_PROPERTIES_BY_ID")
                                                                  .build())

        assert len(update_messages) > 0
        update_message = update_messages[0].decode("utf-8")
        update_message = json.loads(update_message)
        assert update_message["payload"] is not None
        payload = base64.b64decode(update_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        payload_value = base64.b64decode(payload["Properties"][0]["Value"])
        payload_value = json.loads(payload_value)
        assert payload_value["Key"] == "a"
        TestAdminWindow.check_plugin(row=0, id="15",
                                     table_widget=widget.admin_window.tab_widget.currentWidget().plugins_table_widget,
                                     name="Super Chat", version="1.0", description="Chat with anyone")

    def test_plugins_modify_version(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="plugins", action="GET_GROUP_PROPERTIES",
                                               payload=TestAdminWindow.PLUGINS_RESPONSE, navigate_to_tab=2)

        item = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0, 2)
        rect = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(), "a")

        item = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0, 4)
        rect = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())

        qApp.processEvents()
        qtbot.wait(100)
        update_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                                  .having("targetAction", "SET_PROPERTIES_BY_ID")
                                                                  .build())

        assert len(update_messages) > 0
        update_message = update_messages[0].decode("utf-8")
        update_message = json.loads(update_message)
        assert update_message["payload"] is not None
        payload = base64.b64decode(update_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        payload_value = base64.b64decode(payload["Properties"][0]["Value"])
        payload_value = json.loads(payload_value)
        assert payload_value["Version"] == "a"
        TestAdminWindow.check_plugin(row=0, id="15",
                                     table_widget=widget.admin_window.tab_widget.currentWidget().plugins_table_widget,
                                     name="Super Chat", key="abc123", description="Chat with anyone")

    def test_plugins_modify_description(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="plugins", action="GET_GROUP_PROPERTIES",
                                               payload=TestAdminWindow.PLUGINS_RESPONSE, navigate_to_tab=2)

        item = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0, 4)
        rect = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(), "a")

        item = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0, 1)
        rect = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())

        qApp.processEvents()
        qtbot.wait(100)
        update_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                                  .having("targetAction", "SET_PROPERTIES_BY_ID")
                                                                  .build())
        assert len(update_messages) > 0
        update_message = update_messages[0].decode("utf-8")
        update_message = json.loads(update_message)
        assert update_message["payload"] is not None
        payload = base64.b64decode(update_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        payload_value = base64.b64decode(payload["Properties"][0]["Value"])
        payload_value = json.loads(payload_value)
        assert payload_value["Description"] == "a"
        TestAdminWindow.check_plugin(row=0, id="15",
                                     table_widget=widget.admin_window.tab_widget.currentWidget().plugins_table_widget,
                                     name="Super Chat", version="1.0", key="abc123")

    def test_plugins_delete(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="plugins", action="GET_GROUP_PROPERTIES",
                                               payload=TestAdminWindow.PLUGINS_RESPONSE, navigate_to_tab=2)

        assert widget.admin_window.tab_widget.currentWidget().plugin_delete_button.isEnabled() == False

        item = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0, 4)
        rect = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(), "a")

        assert widget.admin_window.tab_widget.currentWidget().plugin_delete_button.isEnabled() == True
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().plugin_delete_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        qtbot.wait(100)
        delete_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                                  .having("targetAction", "DELETE_NAMED_PROPERTIES")
                                                                  .build())

        assert len(delete_messages) > 0
        delete_message = delete_messages[0].decode("utf-8")
        delete_message = json.loads(delete_message)
        assert delete_message["payload"] is not None
        payload = base64.b64decode(delete_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert len(payload["Properties"]) == 1
        assert payload["Properties"][0]["Name"] == "Super Chat"

    def test_plugins_add_ok(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="plugins", action="GET_GROUP_PROPERTIES",
                                               payload=TestAdminWindow.PLUGINS_RESPONSE, navigate_to_tab=2)

        assert widget.admin_window.tab_widget.currentWidget().plugin_add_button.isEnabled() == True
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().plugin_add_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_plugin_dialog.name_input, "Food Fight", delay=1)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_plugin_dialog.version_input, "0.96 beta", delay=1)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_plugin_dialog.key_input, "def456", delay=1)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_plugin_dialog.description_input,
                        "Text-based food fight game", delay=1)

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().add_plugin_dialog.ok_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        qtbot.wait(100)
        add_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "CREATE_NAMED_PROPERTIES")
                                                               .build())

        assert len(add_messages) > 0
        add_message = add_messages[0].decode("utf-8")
        add_message = json.loads(add_message)
        assert add_message["payload"] is not None
        payload = base64.b64decode(add_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["Properties"][0]["Name"] == "Food Fight"

        payload_value = base64.b64decode(payload["Properties"][0]["Value"])
        payload_value = json.loads(payload_value)
        assert payload_value["Version"] == "0.96 beta"
        assert payload_value["Key"] == "def456"
        assert payload_value["Description"] == "Text-based food fight game"
        assert not widget.admin_window.tab_widget.currentWidget().add_plugin_dialog.isVisible()

    def test_plugins_add_cancel(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_login(server_good_logon, qtbot, main_window, widget, context,
                                               request_id="plugins", action="GET_GROUP_PROPERTIES",
                                               payload=TestAdminWindow.PLUGINS_RESPONSE, navigate_to_tab=2)

        assert widget.admin_window.tab_widget.currentWidget().plugin_add_button.isEnabled()
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().plugin_add_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_plugin_dialog.name_input, "Food Fight", delay=1)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_plugin_dialog.version_input, "0.96 beta", delay=1)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_plugin_dialog.key_input, "def456", delay=1)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_plugin_dialog.description_input,
                        "Text-based food fight game", delay=1)

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().add_plugin_dialog.cancel_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        qtbot.wait(100)
        add_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "CREATE_NAMED_PROPERTIES")
                                                               .build())

        assert len(add_messages) == 0
        assert not widget.admin_window.tab_widget.currentWidget().add_plugin_dialog.isVisible()

    def test_users_populate_from_response(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=3)

        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().user_selection_box, "8: AdminGUI User")

        assert widget.admin_window.tab_widget.currentWidget().first_name_text.toPlainText() == "AdminGUI"
        assert widget.admin_window.tab_widget.currentWidget().last_name_text.toPlainText() == "User"

        assert widget.admin_window.tab_widget.currentWidget().exclude_from_lookup_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().black_listed_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().banned_checkbox.isChecked()

        assert len(widget.admin_window.tab_widget.currentWidget().assigned_roles_list) == 1
        assert widget.admin_window.tab_widget.currentWidget().assigned_roles_list.item(0).text() == "9: SuperAdminRole"

    def test_users_delete(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=3)

        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().user_selection_box, "23: Test User 3")
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().delete_user_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        qtbot.wait(100)
        delete_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "DELETE_NAMED_PROPERTIES")
                                                               .build())
        assert len(delete_messages) == 1
        delete_message = delete_messages[0].decode("utf-8")
        delete_message = json.loads(delete_message)
        assert delete_message["payload"] is not None
        payload = base64.b64decode(delete_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["Properties"][0]["Name"] == "Test.User 3"

    def test_users_modify_all(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=3)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().user_selection_box, "23: Test User 3")

        widget.admin_window.tab_widget.currentWidget().first_name_text.clear()
        widget.admin_window.tab_widget.currentWidget().last_name_text.clear()

        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().first_name_text, "Ben")
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().last_name_text, "Dover")

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().exclude_from_lookup_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().black_listed_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().banned_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        item = widget.admin_window.tab_widget.currentWidget().unassigned_roles_list.item(0)
        rect = widget.admin_window.tab_widget.currentWidget().unassigned_roles_list.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().unassigned_roles_list.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().assign_role_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().submit_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        qtbot.wait(100)
        modify_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "SET_PROPERTIES_BY_ID")
                                                               .build())

        assert len(modify_messages) == 1
        modify_message = modify_messages[0].decode("utf-8")
        modify_message = json.loads(modify_message)
        assert modify_message["payload"] is not None
        payload = base64.b64decode(modify_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["Properties"][0]["Name"] == "Ben.Dover"
        payload_value = base64.b64decode(payload["Properties"][0]["Value"])
        payload_value = json.loads(payload_value)
        assert payload_value["Id"] == "23"
        assert payload_value["FirstName"] == "Ben"
        assert payload_value["LastName"] == "Dover"
        assert payload_value["PasswordHash"] == ""
        assert payload_value["IpAddress"] == ""
        assert payload_value["FirstLogIn"] == ""
        assert payload_value["LastLogIn"] == ""
        assert not payload_value["ExcludeFromLookup"]
        assert payload_value["Banned"]
        assert payload_value["BlackListed"]
        assert payload_value["AssignedRoleIds"][0] == "9"

    def test_users_modify_remove_role(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=3)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().user_selection_box, "8: AdminGUI User")

        assert widget.admin_window.tab_widget.currentWidget().first_name_text.toPlainText() == "AdminGUI"
        assert widget.admin_window.tab_widget.currentWidget().last_name_text.toPlainText() == "User"

        assert widget.admin_window.tab_widget.currentWidget().exclude_from_lookup_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().black_listed_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().banned_checkbox.isChecked()

        assert len(widget.admin_window.tab_widget.currentWidget().assigned_roles_list) == 1
        assert widget.admin_window.tab_widget.currentWidget().assigned_roles_list.item(0).text() == "9: SuperAdminRole"

        item = widget.admin_window.tab_widget.currentWidget().assigned_roles_list.item(0)
        rect = widget.admin_window.tab_widget.currentWidget().assigned_roles_list.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().assigned_roles_list.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().unassign_role_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().submit_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        qtbot.wait(100)
        modify_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "SET_PROPERTIES_BY_ID")
                                                               .build())

        assert len(modify_messages) == 1
        modify_message = modify_messages[0].decode("utf-8")
        modify_message = json.loads(modify_message)
        assert modify_message["payload"] is not None
        payload = base64.b64decode(modify_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["Properties"][0]["Name"] == "AdminGUI.User"
        payload_value = base64.b64decode(payload["Properties"][0]["Value"])
        payload_value = json.loads(payload_value)
        assert payload_value["Id"] == "8"
        assert payload_value["FirstName"] == "AdminGUI"
        assert payload_value["LastName"] == "User"
        assert payload_value["PasswordHash"] == ""
        assert len(payload_value["IpAddress"]) > 0
        assert len(payload_value["FirstLogIn"]) > 0
        assert len(payload_value["LastLogIn"]) > 0
        assert payload_value["ExcludeFromLookup"]
        assert not payload_value["Banned"]
        assert not payload_value["BlackListed"]

        # the above values were the original values... the only change is the role ids
        assert len(payload_value["AssignedRoleIds"]) == 0

    def test_users_add(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=3)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().user_selection_box, "8: AdminGUI User")

        assert widget.admin_window.tab_widget.currentWidget().first_name_text.toPlainText() == "AdminGUI"
        assert widget.admin_window.tab_widget.currentWidget().last_name_text.toPlainText() == "User"

        assert widget.admin_window.tab_widget.currentWidget().exclude_from_lookup_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().black_listed_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().banned_checkbox.isChecked()

        assert len(widget.admin_window.tab_widget.currentWidget().assigned_roles_list) == 1
        assert widget.admin_window.tab_widget.currentWidget().assigned_roles_list.item(0).text() == "9: SuperAdminRole"

        widget.admin_window.tab_widget.currentWidget().first_name_text.clear()
        widget.admin_window.tab_widget.currentWidget().last_name_text.clear()

        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().first_name_text, "Johnny")
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().last_name_text, "Silverhand")

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().new_user_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        qtbot.wait(100)
        modify_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "CREATE_NAMED_PROPERTIES")
                                                               .build())

        assert len(modify_messages) == 1
        modify_message = modify_messages[0].decode("utf-8")
        modify_message = json.loads(modify_message)
        assert modify_message["payload"] is not None
        payload = base64.b64decode(modify_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["Properties"][0]["Name"] == "Johnny.Silverhand"
        payload_value = base64.b64decode(payload["Properties"][0]["Value"])
        payload_value = json.loads(payload_value)
        assert len(payload_value["Id"]) == 0
        assert payload_value["FirstName"] == "Johnny"
        assert payload_value["LastName"] == "Silverhand"
        assert payload_value["PasswordHash"] == ""
        assert len(payload_value["IpAddress"]) == 0
        assert len(payload_value["FirstLogIn"]) == 0
        assert len(payload_value["LastLogIn"]) == 0
        assert payload_value["ExcludeFromLookup"]
        assert not payload_value["Banned"]
        assert not payload_value["BlackListed"]
        assert len(payload_value["AssignedRoleIds"]) == 1
        assert payload_value["AssignedRoleIds"][0] == "9"

    def test_roles_populate_from_response(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=4)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().role_selection_box, "29: Registered User")

        assert widget.admin_window.tab_widget.currentWidget().role_name_text.toPlainText() == "Registered User"
        assert widget.admin_window.tab_widget.currentWidget().role_enabled_checkbox.isChecked()
        assert len(widget.admin_window.tab_widget.currentWidget().date_created_value_label.text()) > 0

        assert not widget.admin_window.tab_widget.currentWidget().super_admin_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().view_properties_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().edit_properties_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().view_feeds_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().subscribe_feeds_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().view_messages_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().post_messages_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().user_lookup_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().access_all_plugins_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().connect_remotely_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().limit_connection_time_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().limit_daily_connections_checkbox.isChecked()

        assert widget.admin_window.tab_widget.currentWidget().minutes_per_connection_text.toPlainText() == "60"
        assert widget.admin_window.tab_widget.currentWidget().daily_connections_text.toPlainText() == "3"

        assert len(widget.admin_window.tab_widget.currentWidget().accessible_plugins_list) == 1
        assert widget.admin_window.tab_widget.currentWidget().accessible_plugins_list.item(0).text() == "15: Super Chat"

    def test_roles_delete(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=4)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().role_selection_box, "29: Registered User")

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().delete_role_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        qtbot.wait(100)
        delete_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "DELETE_NAMED_PROPERTIES")
                                                               .build())
        assert len(delete_messages) == 1
        delete_message = delete_messages[0].decode("utf-8")
        delete_message = json.loads(delete_message)
        assert delete_message["payload"] is not None
        payload = base64.b64decode(delete_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["Properties"][0]["Name"] == "Registered User"

    def test_roles_modify_all(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=4)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().role_selection_box, "9: Super Admin")

        assert widget.admin_window.tab_widget.currentWidget().role_name_text.toPlainText() == "SuperAdminRole"
        assert widget.admin_window.tab_widget.currentWidget().role_enabled_checkbox.isChecked()
        assert len(widget.admin_window.tab_widget.currentWidget().date_created_value_label.text()) == 0

        assert widget.admin_window.tab_widget.currentWidget().super_admin_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().view_properties_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().edit_properties_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().view_feeds_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().subscribe_feeds_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().view_messages_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().post_messages_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().user_lookup_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().access_all_plugins_checkbox.isChecked()
        assert widget.admin_window.tab_widget.currentWidget().connect_remotely_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().limit_connection_time_checkbox.isChecked()
        assert not widget.admin_window.tab_widget.currentWidget().limit_daily_connections_checkbox.isChecked()

        assert widget.admin_window.tab_widget.currentWidget().minutes_per_connection_text.toPlainText() == ""
        assert widget.admin_window.tab_widget.currentWidget().daily_connections_text.toPlainText() == ""

        assert len(widget.admin_window.tab_widget.currentWidget().accessible_plugins_list) == 0

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().role_enabled_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().super_admin_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().view_properties_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().edit_properties_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().view_feeds_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().subscribe_feeds_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().view_messages_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().post_messages_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().user_lookup_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().access_all_plugins_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().connect_remotely_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().limit_connection_time_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().limit_daily_connections_checkbox,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        widget.admin_window.tab_widget.currentWidget().minutes_per_connection_text.clear()
        widget.admin_window.tab_widget.currentWidget().daily_connections_text.clear()

        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().minutes_per_connection_text, "100")
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().daily_connections_text, "5")

        item = widget.admin_window.tab_widget.currentWidget().unaccessible_plugins_list.item(0)
        rect = widget.admin_window.tab_widget.currentWidget().unaccessible_plugins_list.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().unaccessible_plugins_list.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().access_plugin_add_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().submit_role_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        qtbot.wait(100)
        modify_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "SET_PROPERTIES_BY_ID")
                                                               .build())
        assert len(modify_messages) == 1
        modify_message = modify_messages[0].decode("utf-8")
        modify_message = json.loads(modify_message)
        assert modify_message["payload"] is not None
        payload = base64.b64decode(modify_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["Properties"][0]["Name"] == "SuperAdminRole"
        payload_value = base64.b64decode(payload["Properties"][0]["Value"])
        payload_value = json.loads(payload_value)

        assert payload_value["Id"] == "9"
        assert payload_value["Name"] == "SuperAdminRole"
        assert not payload_value["Enabled"]
        assert payload_value["DateCreated"] == ""
        assert not payload_value["SuperAdmin"]
        assert payload_value["ViewProps"]
        assert payload_value["EditProps"]
        assert payload_value["ViewFeeds"]
        assert payload_value["SubscribeFeeds"]
        assert payload_value["ViewMessages"]
        assert payload_value["PostMessages"]
        assert payload_value["UserLookup"]
        assert not payload_value["AllPlugins"]
        assert not payload_value["ConnectRemotely"]
        assert payload_value["LimitConnTime"]
        assert payload_value["MinutesLimit"] == "100"
        assert payload_value["LimitDailyConns"]
        assert payload_value["MaxDailyConns"] == "5"
        assert len(payload_value["AccessiblePlugins"]) == 1
        assert payload_value["AccessiblePlugins"][0] == "15"

    def test_roles_modify_remove_plugin(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=4)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().role_selection_box, "29: Registered User")

        item = widget.admin_window.tab_widget.currentWidget().accessible_plugins_list.item(0)
        rect = widget.admin_window.tab_widget.currentWidget().accessible_plugins_list.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().accessible_plugins_list.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().access_plugin_remove_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().submit_role_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        qtbot.wait(100)
        modify_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                               .having("targetAction", "SET_PROPERTIES_BY_ID")
                                                               .build())
        assert len(modify_messages) == 1
        modify_message = modify_messages[0].decode("utf-8")
        modify_message = json.loads(modify_message)
        assert modify_message["payload"] is not None
        payload = base64.b64decode(modify_message["payload"])
        payload = json.loads(payload)
        assert payload is not None
        assert payload["Properties"][0]["Name"] == "Registered User"
        payload_value = base64.b64decode(payload["Properties"][0]["Value"])
        payload_value = json.loads(payload_value)

        assert payload_value["Id"] == "29"
        assert payload_value["Name"] == "Registered User"
        assert payload_value["Enabled"]
        assert len(payload_value["DateCreated"]) > 0
        assert not payload_value["SuperAdmin"]
        assert not payload_value["ViewProps"]
        assert not payload_value["EditProps"]
        assert payload_value["ViewFeeds"]
        assert payload_value["SubscribeFeeds"]
        assert payload_value["ViewMessages"]
        assert payload_value["PostMessages"]
        assert payload_value["UserLookup"]
        assert not payload_value["AllPlugins"]
        assert payload_value["ConnectRemotely"]
        assert payload_value["LimitConnTime"]
        assert payload_value["MinutesLimit"] == "60"
        assert payload_value["LimitDailyConns"]
        assert payload_value["MaxDailyConns"] == "3"
        assert len(payload_value["AccessiblePlugins"]) == 0

    @pytest.mark.skip(reason="work in progress")
    def test_roles_add(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=4)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().role_selection_box, "29: Registered User")

        #qtbot.wait(10000)

    @pytest.mark.skip(reason="work in progress")
    def test_roles_plugins_changed_add_new(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=4)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().role_selection_box, "29: Registered User")

        #qtbot.wait(10000)

    @pytest.mark.skip(reason="work in progress")
    def test_roles_plugins_changed_delete(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=4)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().role_selection_box, "29: Registered User")

        #qtbot.wait(10000)

    @pytest.mark.skip(reason="work in progress")
    def test_users_roles_changed_add_new(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=4)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().role_selection_box, "29: Registered User")

        #qtbot.wait(10000)

    @pytest.mark.skip(reason="work in progress")
    def test_users_roles_changed_delete(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.setup_server_and_all_listeners(server_good_logon, qtbot, main_window, widget, context, tab_index=4)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().role_selection_box, "29: Registered User")

        #qtbot.wait(10000)
