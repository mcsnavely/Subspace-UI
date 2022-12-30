import base64
import json

from PyQt5.QtWidgets import qApp
from pytestqt.qt_compat import qt_api

from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
from tests.BaseServerTestWithUi import BaseServerTestWithUi


class TestAdminWindow(BaseServerTestWithUi):

    @staticmethod
    def connect_and_login(qtbot, main_window, widget, context):
        qtbot.addWidget(main_window)
        main_window.show()
        qtbot.mouseClick(widget.connect_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitSignal(
            context.get_controller("main_controller").network_status_model.network_status_model_changed)
        qtbot.waitForWindowShown(main_window)
        qApp.processEvents()

    def test_admin_show(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.connect_and_login(qtbot, main_window, widget, context)
        assert widget.statusbar.currentMessage() == "Phase: connected"

        qtbot.mouseClick(widget.admin_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitForWindowShown(widget.admin_window)
        assert widget.admin_window is not None

    def test_system_props_populates_from_response(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.connect_and_login(qtbot, main_window, widget, context)
        assert widget.statusbar.currentMessage() == "Phase: connected"

        # give new response matches to mock server...
        sys_props_resp_payload = '{"Properties":[{"Id":1,"Name":"SystemName","GroupId":2,"GroupName":"system",' \
                                 '"Value":"Electric Gypsy"},{"Id":2,"Name":"SystemDescription","GroupId":2,' \
                                 '"GroupName":"system","Value":"De-Centralize!"},{"Id":3,"Name":"SystemInfo",' \
                                 '"GroupId":2,"GroupName":"system","Value":"mac pro"},{"Id":4,"Name":"SubspaceVersion",' \
                                 '"GroupId":2,"GroupName":"system","Value":"0.1.0 alpha, April 2022"},{"Id":5,' \
                                 '"Name":"SystemBanner","GroupId":2,"GroupName":"system","Value":""},{"Id":6,' \
                                 '"Name":"OwnerName","GroupId":2,"GroupName":"system","Value":"jane owner"},{"Id":15,' \
                                 '"Name":"OwnerAvatar","GroupId":2,"GroupName":"system","Value":" "}]}'
        matcher_response_list = [
            (MessageMatcherBuilder(False)
             .having("requestId", "system")
             .having("targetAction", "GET_GROUP_PROPERTIES")
             .build(),
             BaseServerTestWithUi.create_response_message(request_id="system", target_action="GET_GROUP_PROPERTIES",
                                                          payload=sys_props_resp_payload, response_code=0))
        ]
        server_good_logon.matcher_response = matcher_response_list

        qtbot.mouseClick(widget.admin_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitForWindowShown(widget.admin_window)
        widget.admin_window.tab_widget.setCurrentIndex(0)  # system properties tab

        assert widget.admin_window is not None
        assert widget.admin_window.tab_widget.currentWidget().system_name_edit.toPlainText() == "Electric Gypsy"
        assert widget.admin_window.tab_widget.currentWidget().system_description_edit.toPlainText() == "De-Centralize!"
        assert widget.admin_window.tab_widget.currentWidget().system_info_edit.toPlainText() == "mac pro"
        assert widget.admin_window.tab_widget.currentWidget().version_text.text() == "0.1.0 alpha, April 2022"
        assert widget.admin_window.tab_widget.currentWidget().owner_name_edit.toPlainText() == "jane owner"

    def test_system_props_modify(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.connect_and_login(qtbot, main_window, widget, context)
        assert widget.statusbar.currentMessage() == "Phase: connected"

        # give new response matches to mock server...
        sys_props_resp_payload = '{"Properties":[{"Id":1,"Name":"SystemName","GroupId":2,"GroupName":"system",' \
                                 '"Value":"Electric Gypsy"},{"Id":2,"Name":"SystemDescription","GroupId":2,' \
                                 '"GroupName":"system","Value":"De-Centralize!"},{"Id":3,"Name":"SystemInfo",' \
                                 '"GroupId":2,"GroupName":"system","Value":"mac pro"},{"Id":4,"Name":"SubspaceVersion",' \
                                 '"GroupId":2,"GroupName":"system","Value":"0.1.0 alpha, April 2022"},{"Id":5,' \
                                 '"Name":"SystemBanner","GroupId":2,"GroupName":"system","Value":""},{"Id":6,' \
                                 '"Name":"OwnerName","GroupId":2,"GroupName":"system","Value":"jane owner"},{"Id":15,' \
                                 '"Name":"OwnerAvatar","GroupId":2,"GroupName":"system","Value":" "}]}'
        matcher_response_list = [
            (MessageMatcherBuilder(False)
             .having("requestId", "system")
             .having("targetAction", "GET_GROUP_PROPERTIES")
             .build(),
             BaseServerTestWithUi.create_response_message(request_id="system", target_action="GET_GROUP_PROPERTIES",
                                                          payload=sys_props_resp_payload, response_code=0))
        ]
        server_good_logon.matcher_response = matcher_response_list

        qtbot.mouseClick(widget.admin_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitForWindowShown(widget.admin_window)
        widget.admin_window.tab_widget.setCurrentIndex(0)  # system properties tab

        widget.admin_window.tab_widget.currentWidget().system_name_edit.setPlainText("Blue Tile Lounge")
        widget.admin_window.tab_widget.currentWidget().system_description_edit.setPlainText("new description")
        widget.admin_window.tab_widget.currentWidget().system_info_edit.setPlainText("TRS-80")
        widget.admin_window.tab_widget.currentWidget().owner_name_edit.setPlainText("bare root")

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().system_info_submit_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)
        qApp.processEvents()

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
        TestAdminWindow.connect_and_login(qtbot, main_window, widget, context)
        assert widget.statusbar.currentMessage() == "Phase: connected"

        # give new response matches to mock server...
        props_resp_payload = '{"Properties":[{"Id":1,"Name":"SystemName","GroupId":1,"GroupName":"properties",' \
                                 '"Value":"Electric Gypsy"},{"Id":2,"Name":"SystemDescription","GroupId":1,' \
                                 '"GroupName":"properties","Value":"De-Centralize!"},{"Id":3,"Name":"SystemInfo",' \
                                 '"GroupId":1,"GroupName":"properties","Value":"mac pro"},{"Id":4,"Name":"SubspaceVersion",' \
                                 '"GroupId":1,"GroupName":"properties","Value":"0.1.0 alpha, April 2022"},{"Id":5,' \
                                 '"Name":"SystemBanner","GroupId":1,"GroupName":"properties","Value":""},{"Id":6,' \
                                 '"Name":"OwnerName","GroupId":1,"GroupName":"properties","Value":"jane owner"},{"Id":15,' \
                                 '"Name":"OwnerAvatar","GroupId":2,"GroupName":"properties","Value":" "}]}'
        matcher_response_list = [
            (MessageMatcherBuilder(False)
             .having("requestId", "properties")
             .having("targetAction", "GET_GROUP_PROPERTIES")
             .build(),
             BaseServerTestWithUi.create_response_message(request_id="properties", target_action="GET_GROUP_PROPERTIES",
                                                          payload=props_resp_payload, response_code=0))
        ]
        server_good_logon.matcher_response = matcher_response_list

        qtbot.mouseClick(widget.admin_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitForWindowShown(widget.admin_window)
        widget.admin_window.tab_widget.setCurrentIndex(1)  # properties tab

        assert widget.admin_window.tab_widget.currentWidget().table_widget.item(0,2).text() == "Electric Gypsy"
        assert widget.admin_window.tab_widget.currentWidget().table_widget.item(1,2).text() == "De-Centralize!"
        assert widget.admin_window.tab_widget.currentWidget().table_widget.item(2,2).text() == "mac pro"
        assert widget.admin_window.tab_widget.currentWidget().table_widget.item(3,2).text() == "0.1.0 alpha, April 2022"
        assert widget.admin_window.tab_widget.currentWidget().table_widget.item(5,2).text() == "jane owner"

    def test_props_modify(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.connect_and_login(qtbot, main_window, widget, context)
        assert widget.statusbar.currentMessage() == "Phase: connected"

        # give new response matches to mock server...
        props_resp_payload = '{"Properties":[{"Id":1,"Name":"SystemName","GroupId":1,"GroupName":"properties",' \
                                 '"Value":"Electric Gypsy"},{"Id":2,"Name":"SystemDescription","GroupId":1,' \
                                 '"GroupName":"properties","Value":"De-Centralize!"},{"Id":3,"Name":"SystemInfo",' \
                                 '"GroupId":1,"GroupName":"properties","Value":"mac pro"},{"Id":4,"Name":"SubspaceVersion",' \
                                 '"GroupId":1,"GroupName":"properties","Value":"0.1.0 alpha, April 2022"},{"Id":5,' \
                                 '"Name":"SystemBanner","GroupId":1,"GroupName":"properties","Value":""},{"Id":6,' \
                                 '"Name":"OwnerName","GroupId":1,"GroupName":"properties","Value":"jane owner"},{"Id":15,' \
                                 '"Name":"OwnerAvatar","GroupId":2,"GroupName":"properties","Value":" "}]}'
        matcher_response_list = [
            (MessageMatcherBuilder(False)
             .having("requestId", "properties")
             .having("targetAction", "GET_GROUP_PROPERTIES")
             .build(),
             BaseServerTestWithUi.create_response_message(request_id="properties", target_action="GET_GROUP_PROPERTIES",
                                                          payload=props_resp_payload, response_code=0))
        ]
        server_good_logon.matcher_response = matcher_response_list

        qtbot.mouseClick(widget.admin_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitForWindowShown(widget.admin_window)
        widget.admin_window.tab_widget.setCurrentIndex(1)  # properties tab

        item = widget.admin_window.tab_widget.currentWidget().table_widget.item(5,2)
        rect = widget.admin_window.tab_widget.currentWidget().table_widget.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().table_widget.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())

        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().table_widget.viewport(), "x")

        item = widget.admin_window.tab_widget.currentWidget().table_widget.item(4,2)
        rect = widget.admin_window.tab_widget.currentWidget().table_widget.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().table_widget.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())

        qApp.processEvents()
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
        TestAdminWindow.connect_and_login(qtbot, main_window, widget, context)
        assert widget.statusbar.currentMessage() == "Phase: connected"

        # give new response matches to mock server...
        props_resp_payload = '{"Properties":[{"Id":1,"Name":"SystemName","GroupId":1,"GroupName":"properties",' \
                                 '"Value":"Electric Gypsy"},{"Id":2,"Name":"SystemDescription","GroupId":1,' \
                                 '"GroupName":"properties","Value":"De-Centralize!"},{"Id":3,"Name":"SystemInfo",' \
                                 '"GroupId":1,"GroupName":"properties","Value":"mac pro"},{"Id":4,"Name":"SubspaceVersion",' \
                                 '"GroupId":1,"GroupName":"properties","Value":"0.1.0 alpha, April 2022"},{"Id":5,' \
                                 '"Name":"SystemBanner","GroupId":1,"GroupName":"properties","Value":""},{"Id":6,' \
                                 '"Name":"OwnerName","GroupId":1,"GroupName":"properties","Value":"jane owner"},{"Id":15,' \
                                 '"Name":"OwnerAvatar","GroupId":2,"GroupName":"properties","Value":" "}]}'
        matcher_response_list = [
            (MessageMatcherBuilder(False)
             .having("requestId", "properties")
             .having("targetAction", "GET_GROUP_PROPERTIES")
             .build(),
             BaseServerTestWithUi.create_response_message(request_id="properties", target_action="GET_GROUP_PROPERTIES",
                                                          payload=props_resp_payload, response_code=0))
        ]
        server_good_logon.matcher_response = matcher_response_list

        qtbot.mouseClick(widget.admin_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitForWindowShown(widget.admin_window)
        widget.admin_window.tab_widget.setCurrentIndex(1)  # properties tab

        item = widget.admin_window.tab_widget.currentWidget().table_widget.item(5,2)
        rect = widget.admin_window.tab_widget.currentWidget().table_widget.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().table_widget.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().delete_button, qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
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
        TestAdminWindow.connect_and_login(qtbot, main_window, widget, context)
        assert widget.statusbar.currentMessage() == "Phase: connected"

        # give new response matches to mock server...
        props_resp_payload = '{"Properties":[{"Id":1,"Name":"SystemName","GroupId":1,"GroupName":"properties",' \
                                 '"Value":"Electric Gypsy"},{"Id":2,"Name":"SystemDescription","GroupId":1,' \
                                 '"GroupName":"properties","Value":"De-Centralize!"},{"Id":3,"Name":"SystemInfo",' \
                                 '"GroupId":1,"GroupName":"properties","Value":"mac pro"},{"Id":4,"Name":"SubspaceVersion",' \
                                 '"GroupId":1,"GroupName":"properties","Value":"0.1.0 alpha, April 2022"},{"Id":5,' \
                                 '"Name":"SystemBanner","GroupId":1,"GroupName":"properties","Value":""},{"Id":6,' \
                                 '"Name":"OwnerName","GroupId":1,"GroupName":"properties","Value":"jane owner"},{"Id":15,' \
                                 '"Name":"OwnerAvatar","GroupId":2,"GroupName":"properties","Value":" "}]}'
        matcher_response_list = [
            (MessageMatcherBuilder(False)
             .having("requestId", "properties")
             .having("targetAction", "GET_GROUP_PROPERTIES")
             .build(),
             BaseServerTestWithUi.create_response_message(request_id="properties", target_action="GET_GROUP_PROPERTIES",
                                                          payload=props_resp_payload, response_code=0))
        ]
        server_good_logon.matcher_response = matcher_response_list

        qtbot.mouseClick(widget.admin_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitForWindowShown(widget.admin_window)
        widget.admin_window.tab_widget.setCurrentIndex(1)  # properties tab

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().add_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_property_dialog.name_input, "acme", delay=1)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_property_dialog.value_input, "various explosives", delay=1)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().add_property_dialog.ok_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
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
        assert widget.admin_window.tab_widget.currentWidget().add_property_dialog.isVisible() == False

    def test_props_add_cancel(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.connect_and_login(qtbot, main_window, widget, context)
        assert widget.statusbar.currentMessage() == "Phase: connected"

        # give new response matches to mock server...
        props_resp_payload = '{"Properties":[{"Id":1,"Name":"SystemName","GroupId":1,"GroupName":"properties",' \
                                 '"Value":"Electric Gypsy"},{"Id":2,"Name":"SystemDescription","GroupId":1,' \
                                 '"GroupName":"properties","Value":"De-Centralize!"},{"Id":3,"Name":"SystemInfo",' \
                                 '"GroupId":1,"GroupName":"properties","Value":"mac pro"},{"Id":4,"Name":"SubspaceVersion",' \
                                 '"GroupId":1,"GroupName":"properties","Value":"0.1.0 alpha, April 2022"},{"Id":5,' \
                                 '"Name":"SystemBanner","GroupId":1,"GroupName":"properties","Value":""},{"Id":6,' \
                                 '"Name":"OwnerName","GroupId":1,"GroupName":"properties","Value":"jane owner"},{"Id":15,' \
                                 '"Name":"OwnerAvatar","GroupId":2,"GroupName":"properties","Value":" "}]}'
        matcher_response_list = [
            (MessageMatcherBuilder(False)
             .having("requestId", "properties")
             .having("targetAction", "GET_GROUP_PROPERTIES")
             .build(),
             BaseServerTestWithUi.create_response_message(request_id="properties", target_action="GET_GROUP_PROPERTIES",
                                                          payload=props_resp_payload, response_code=0))
        ]
        server_good_logon.matcher_response = matcher_response_list

        qtbot.mouseClick(widget.admin_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitForWindowShown(widget.admin_window)
        widget.admin_window.tab_widget.setCurrentIndex(1)  # properties tab

        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().add_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_property_dialog.name_input, "acme", delay=1)
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().add_property_dialog.value_input, "various explosives", delay=1)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().add_property_dialog.cancel_button,
                         qt_api.QtCore.Qt.MouseButton.LeftButton)

        qApp.processEvents()
        add_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                                 .having("targetAction", "CREATE_NAMED_PROPERTIES")
                                                                 .build())
        assert len(add_messages) == 0
        assert widget.admin_window.tab_widget.currentWidget().add_property_dialog.isVisible() == False

    def test_plugins_load_from_response(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.connect_and_login(qtbot, main_window, widget, context)
        assert widget.statusbar.currentMessage() == "Phase: connected"

        # give new response matches to mock server...
        props_resp_payload = "{\"Properties\":[{\"Id\": 15, \"Name\": \"Super Chat\", \"GroupId\": 3, " \
                             "\"GroupName\": \"plugins\", \"Value\": \"eyJWZXJzaW9uIjogIjEuMCIsICJLZXkiOiAiYWJjMTIzIiwgIkRlc2NyaXB0aW9uIjogIkNoYXQgd2l0aCBhbnlvbmUifQo=\"}]}"

        matcher_response_list = [
            (MessageMatcherBuilder(False)
             .having("requestId", "plugins")
             .having("targetAction", "GET_GROUP_PROPERTIES")
             .build(),
             BaseServerTestWithUi.create_response_message(request_id="plugins", target_action="GET_GROUP_PROPERTIES",
                                                          payload=props_resp_payload, response_code=0))
        ]
        server_good_logon.matcher_response = matcher_response_list

        qtbot.mouseClick(widget.admin_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitForWindowShown(widget.admin_window)
        widget.admin_window.tab_widget.setCurrentIndex(2)  # plugins tab

        assert widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,0).text() == "15"
        assert widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,1).text() == "Super Chat"
        assert widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,2).text() == "1.0"
        assert widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,3).text() == "abc123"
        assert widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,4).text() == "Chat with anyone"

    def test_plugins_modify_name(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.connect_and_login(qtbot, main_window, widget, context)
        assert widget.statusbar.currentMessage() == "Phase: connected"

        # give new response matches to mock server...
        props_resp_payload = "{\"Properties\":[{\"Id\": 15, \"Name\": \"Super Chat\", \"GroupId\": 3, " \
                             "\"GroupName\": \"plugins\", \"Value\": \"eyJWZXJzaW9uIjogIjEuMCIsICJLZXkiOiAiYWJjMTIzIiwgIkRlc2NyaXB0aW9uIjogIkNoYXQgd2l0aCBhbnlvbmUifQo=\"}]}"

        matcher_response_list = [
            (MessageMatcherBuilder(False)
             .having("requestId", "plugins")
             .having("targetAction", "GET_GROUP_PROPERTIES")
             .build(),
             BaseServerTestWithUi.create_response_message(request_id="plugins", target_action="GET_GROUP_PROPERTIES",
                                                          payload=props_resp_payload, response_code=0))
        ]
        server_good_logon.matcher_response = matcher_response_list

        qtbot.mouseClick(widget.admin_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitForWindowShown(widget.admin_window)
        widget.admin_window.tab_widget.setCurrentIndex(2)  # plugins tab

        item = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,1)
        rect = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(), "a")

        item = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,3)
        rect = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())

        qApp.processEvents()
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
        assert widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,0).text() == "15"
        assert widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,2).text() == "1.0"
        assert widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,3).text() == "abc123"
        assert widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,4).text() == "Chat with anyone"


    def test_plugins_modify_key(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.connect_and_login(qtbot, main_window, widget, context)
        assert widget.statusbar.currentMessage() == "Phase: connected"

        # give new response matches to mock server...
        props_resp_payload = "{\"Properties\":[{\"Id\": 15, \"Name\": \"Super Chat\", \"GroupId\": 3, " \
                             "\"GroupName\": \"plugins\", \"Value\": \"eyJWZXJzaW9uIjogIjEuMCIsICJLZXkiOiAiYWJjMTIzIiwgIkRlc2NyaXB0aW9uIjogIkNoYXQgd2l0aCBhbnlvbmUifQo=\"}]}"

        matcher_response_list = [
            (MessageMatcherBuilder(False)
             .having("requestId", "plugins")
             .having("targetAction", "GET_GROUP_PROPERTIES")
             .build(),
             BaseServerTestWithUi.create_response_message(request_id="plugins", target_action="GET_GROUP_PROPERTIES",
                                                          payload=props_resp_payload, response_code=0))
        ]
        server_good_logon.matcher_response = matcher_response_list

        qtbot.mouseClick(widget.admin_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitForWindowShown(widget.admin_window)
        widget.admin_window.tab_widget.setCurrentIndex(2)  # plugins tab

        item = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,3)
        rect = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(), "a")

        item = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,4)
        rect = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())

        qApp.processEvents()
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
        assert widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,0).text() == "15"
        assert widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,1).text() == "Super Chat"
        assert widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,2).text() == "1.0"
        assert widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,4).text() == "Chat with anyone"


    def test_plugins_modify_version(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.connect_and_login(qtbot, main_window, widget, context)
        assert widget.statusbar.currentMessage() == "Phase: connected"

        # give new response matches to mock server...
        props_resp_payload = "{\"Properties\":[{\"Id\": 15, \"Name\": \"Super Chat\", \"GroupId\": 3, " \
                             "\"GroupName\": \"plugins\", \"Value\": \"eyJWZXJzaW9uIjogIjEuMCIsICJLZXkiOiAiYWJjMTIzIiwgIkRlc2NyaXB0aW9uIjogIkNoYXQgd2l0aCBhbnlvbmUifQo=\"}]}"

        matcher_response_list = [
            (MessageMatcherBuilder(False)
             .having("requestId", "plugins")
             .having("targetAction", "GET_GROUP_PROPERTIES")
             .build(),
             BaseServerTestWithUi.create_response_message(request_id="plugins", target_action="GET_GROUP_PROPERTIES",
                                                          payload=props_resp_payload, response_code=0))
        ]
        server_good_logon.matcher_response = matcher_response_list

        qtbot.mouseClick(widget.admin_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitForWindowShown(widget.admin_window)
        widget.admin_window.tab_widget.setCurrentIndex(2)  # plugins tab

        item = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,2)
        rect = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(), "a")

        item = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,4)
        rect = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())

        qApp.processEvents()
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
        assert widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,0).text() == "15"
        assert widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,1).text() == "Super Chat"
        assert widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,3).text() == "abc123"
        assert widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,4).text() == "Chat with anyone"

    def test_plugins_modify_description(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.connect_and_login(qtbot, main_window, widget, context)
        assert widget.statusbar.currentMessage() == "Phase: connected"

        # give new response matches to mock server...
        props_resp_payload = "{\"Properties\":[{\"Id\": 15, \"Name\": \"Super Chat\", \"GroupId\": 3, " \
                             "\"GroupName\": \"plugins\", \"Value\": \"eyJWZXJzaW9uIjogIjEuMCIsICJLZXkiOiAiYWJjMTIzIiwgIkRlc2NyaXB0aW9uIjogIkNoYXQgd2l0aCBhbnlvbmUifQo=\"}]}"

        matcher_response_list = [
            (MessageMatcherBuilder(False)
             .having("requestId", "plugins")
             .having("targetAction", "GET_GROUP_PROPERTIES")
             .build(),
             BaseServerTestWithUi.create_response_message(request_id="plugins", target_action="GET_GROUP_PROPERTIES",
                                                          payload=props_resp_payload, response_code=0))
        ]
        server_good_logon.matcher_response = matcher_response_list

        qtbot.mouseClick(widget.admin_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitForWindowShown(widget.admin_window)
        widget.admin_window.tab_widget.setCurrentIndex(2)  # plugins tab

        item = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,4)
        rect = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(), "a")

        item = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,1)
        rect = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())

        qApp.processEvents()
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
        assert widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,0).text() == "15"
        assert widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,1).text() == "Super Chat"
        assert widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,2).text() == "1.0"
        assert widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,3).text() == "abc123"

    def test_plugins_delete(self, qtbot, server_good_logon, widget, main_window, context):
        TestAdminWindow.connect_and_login(qtbot, main_window, widget, context)
        assert widget.statusbar.currentMessage() == "Phase: connected"

        # give new response matches to mock server...
        props_resp_payload = "{\"Properties\":[{\"Id\": 15, \"Name\": \"Super Chat\", \"GroupId\": 3, " \
                             "\"GroupName\": \"plugins\", \"Value\": \"eyJWZXJzaW9uIjogIjEuMCIsICJLZXkiOiAiYWJjMTIzIiwgIkRlc2NyaXB0aW9uIjogIkNoYXQgd2l0aCBhbnlvbmUifQo=\"}]}"

        matcher_response_list = [
            (MessageMatcherBuilder(False)
             .having("requestId", "plugins")
             .having("targetAction", "GET_GROUP_PROPERTIES")
             .build(),
             BaseServerTestWithUi.create_response_message(request_id="plugins", target_action="GET_GROUP_PROPERTIES",
                                                          payload=props_resp_payload, response_code=0))
        ]
        server_good_logon.matcher_response = matcher_response_list

        qtbot.mouseClick(widget.admin_button, qt_api.QtCore.Qt.MouseButton.LeftButton)
        qtbot.waitForWindowShown(widget.admin_window)
        widget.admin_window.tab_widget.setCurrentIndex(2)  # plugins tab

        #assert widget.admin_window.tab_widget.currentWidget().delete_button

        item = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,4)
        rect = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())
        qtbot.keyClicks(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(), "a")

        item = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,1)
        rect = widget.admin_window.tab_widget.currentWidget().plugins_table_widget.visualItemRect(item)
        qtbot.mouseClick(widget.admin_window.tab_widget.currentWidget().plugins_table_widget.viewport(),
                         qt_api.QtCore.Qt.MouseButton.LeftButton, pos=rect.center())

        qApp.processEvents()
        update_messages = server_good_logon.get_received_messages(matcher=MessageMatcherBuilder(False)
                                                                 .having("targetAction", "SET_PROPERTIES_BY_ID")
                                                                 .build())
        qtbot.wait(5000)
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
        assert widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,0).text() == "15"
        assert widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,1).text() == "Super Chat"
        assert widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,2).text() == "1.0"
        assert widget.admin_window.tab_widget.currentWidget().plugins_table_widget.item(0,3).text() == "abc123"

