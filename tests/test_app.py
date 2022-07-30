import base64
import sys
import unittest
from unittest import mock

from pyqt5_plugins.examplebutton import QtWidgets

from main_control_bar import UiMainWindow
from messaging import Protocol
from messaging.Protocol import Phase

roles = (
    '{"Name": "super-administrator","Enabled": true,"SuperAdmin": true,"ViewProps": false,"EditProps": false,"ViewFeeds": false,'
    '"SubscribeFeeds": false,"ViewMessages": false,"PostMessages": false,"UserLookup": false,"AllPlugins": true,"ConnectRemotely": true,'
    '"LimitConnTime": false,"MinutesLimit": "","LimitDailyConns": false,"MaxDailyConns": "","AccessiblePluginIds": []}')

admin_user = (
    '{"Id": "", "FirstName": "AdminGUI", "LastName": "User",'
    '"PasswordHash": "HIv+j4AdeXRcRjHQn/82yCqjf8TM5PyUZoPXsza2MDI=", "IpAddress": "127.0.0.1:54171",'
    '"FirstLogIn": "1657306913", "LastLogIn": "1658003458", "ExcludeFromLookup": true, "Banned": false,'
    '"BlackListed": false, "AssignedRoleIds": ["8"]}')


class TestApp(unittest.TestCase):

    @staticmethod
    def to_base64_string(text):
        text_bytes = text.encode("utf-8")
        base64_bytes = base64.b64encode(text_bytes)
        return base64_bytes.decode("utf-8")

    @staticmethod
    def create_response_message(request_id, target_key, target_action, payload, response_code, error_message):
        template = '{{"originalRequestId":"","requestId":"{rid}","processingKey":"","originator":"AdminComponent","originatorType":0,"targetType":1,"targetKey":"{tk}","targetAction":"{ta}","payLoadType":0,"payload":"{pl}","responseCode":{rc},"errorMessage":"{em}"}}'
        base64_payload = "".encode("utf-8")

        if len(payload) > 0:
            base64_payload = TestApp.to_base64_string(payload)

        response_string = template.format(rid=request_id, tk=target_key, ta=target_action, pl=base64_payload,
                                          rc=response_code, em=error_message)
        return response_string.encode("utf-8")

    def setUp(self):
        self.app = QtWidgets.QApplication(sys.argv)
        self.main_window = QtWidgets.QMainWindow()
        self.ui = UiMainWindow(self.main_window)
        self.socket = self.ui.s
        self.main_window.show()

    def setup_protocol_and_socket(self, mock_protocol, mock_socket):
        mock_socket.return_value.recv.decode.return_value = bytes("ABC123".encode("utf-8"))
        mock_protocol._opts.phase = Phase.COMPLETE
        mock_protocol.connect_as_client.return_value = True
        self.ui.protocol = mock_protocol

    @mock.patch('messaging.Protocol')
    @mock.patch('socket.socket')
    def test_connect_and_logon(self, mock_socket, mock_protocol):
        self.setup_protocol_and_socket(mock_protocol, mock_socket)

        self.ui.connect_button.click()
        self.assertEqual(self.ui.protocol._opts.phase, Protocol.Phase.COMPLETE)
        self.assertEqual(self.ui.statusbar.currentMessage(), "Phase: connected")

        # set up the mocked response series...
        mock_protocol.send_all.side_effect = [
            self.create_response_message("test_1", "127.0.0.1:1234", "SHUTDOWN", "", 0, ""),
        ]

        self.ui.shutdown_button.click()
        self.assertEqual(self.ui.statusbar.currentMessage(), "Phase: not connected")

    @mock.patch('messaging.Protocol')
    @mock.patch('socket.socket')
    def test_load_system_props(self, mock_socket, mock_protocol):
        self.setup_protocol_and_socket(mock_protocol, mock_socket)

        self.ui.connect_button.click()
        self.assertEqual(self.ui.protocol._opts.phase, Protocol.Phase.COMPLETE)
        self.assertEqual(self.ui.statusbar.currentMessage(), "Phase: connected")

        # set up the mocked response series...
        mock_protocol.send_all.side_effect = [
            # response get properties for all admin windows
            self.create_response_message(
                "get_props_1", "127.0.0.1:1234", "GET_GROUP_PROPERTIES",
                '{{"Properties":[{{"Id":8,"Name":"SuperAdminRole","GroupId":5,"GroupName":"roles","Value":"{pl}"}}]}}'.format(
                    pl=TestApp.to_base64_string(roles)), 0, ""),
            self.create_response_message(
                "get_props_2", "127.0.0.1:1234", "GET_GROUP_PROPERTIES", '{"Properties":null}', 0, ""),
            self.create_response_message(
                "get_props_3", "127.0.0.1:1234", "GET_GROUP_PROPERTIES",
                '{"Properties":[{"Id":1,"Name":"SystemName","GroupId":2,"GroupName":"system","Value":"Electric Gypsie"},{"Id":2,"Name":"SystemDescription","GroupId":2,"GroupName":"system","Value":"De-Centralize!"},{"Id":3,"Name":"SystemInfo","GroupId":2,"GroupName":"system","Value":"mac pro"},{"Id":4,"Name":"SubspaceVersion","GroupId":2,"GroupName":"system","Value":"0.1.0 alpha, April 2022"},{"Id":5,"Name":"SystemBanner","GroupId":2,"GroupName":"system","Value":""},{"Id":6,"Name":"OwnerName","GroupId":2,"GroupName":"system","Value":"jane owner"},{"Id":15,"Name":"OwnerAvatar","GroupId":2,"GroupName":"system","Value":" "}]}',
                0, ""),
            self.create_response_message(
                "get_props_4", "127.0.0.1:1234", "GET_GROUP_PROPERTIES",
                '{"Properties":[{"Id":10,"Name":"test1","GroupId":1,"GroupName":"properties","Value":"testing"}]}', 0, ""),
            self.create_response_message(
                "get_props_5", "127.0.0.1:1234", "GET_GROUP_PROPERTIES",
                '{{"Properties":[{{"Id":9,"Name":"AdminGUI.User","GroupId":4,"GroupName":"users","Value":"{pl}"}}]}}'.format(
                    pl=TestApp.to_base64_string(admin_user)), 0, ""),

            self.create_response_message("get_props_6", "127.0.0.1:1234", "SHUTDOWN", '', 0, ""),
        ]

        self.ui.admin_button.click()
        self.assertEqual(self.ui.admin_window.tab_widget.currentWidget().system_name_edit.toPlainText(),
                         "Electric Gypsie")
        self.assertEqual(self.ui.admin_window.tab_widget.currentWidget().system_description_edit.toPlainText(),
                         "De-Centralize!")
        self.assertEqual(self.ui.admin_window.tab_widget.currentWidget().version_text.text(), "0.1.0 alpha, April 2022")
        self.assertEqual(self.ui.admin_window.tab_widget.currentWidget().owner_name_edit.toPlainText(),
                         "jane owner")

        self.ui.shutdown_button.click()
        self.assertEqual(self.ui.statusbar.currentMessage(), "Phase: not connected")

    @mock.patch('messaging.Protocol')
    @mock.patch('socket.socket')
    def test_update_system_props(self, mock_socket, mock_protocol):
        self.setup_protocol_and_socket(mock_protocol, mock_socket)

        self.ui.connect_button.click()
        self.assertEqual(self.ui.protocol._opts.phase, Protocol.Phase.COMPLETE)
        self.assertEqual(self.ui.statusbar.currentMessage(), "Phase: connected")

        # set up the mocked response series...
        mock_protocol.send_all.side_effect = [
            # response get properties for all admin windows
            self.create_response_message(
                "get_props_1", "127.0.0.1:1234", "GET_GROUP_PROPERTIES",
                '{{"Properties":[{{"Id":8,"Name":"SuperAdminRole","GroupId":5,"GroupName":"roles","Value":"{pl}"}}]}}'.format(
                    pl=TestApp.to_base64_string(roles)), 0, ""),
            self.create_response_message(
                "get_props_2", "127.0.0.1:1234", "GET_GROUP_PROPERTIES", '{"Properties":null}', 0, ""),
            self.create_response_message(
                "get_props_3", "127.0.0.1:1234", "GET_GROUP_PROPERTIES",
                '{"Properties":[{"Id":1,"Name":"SystemName","GroupId":2,"GroupName":"system","Value":"Electric Gypsie"},{"Id":2,"Name":"SystemDescription","GroupId":2,"GroupName":"system","Value":"De-Centralize!"},{"Id":3,"Name":"SystemInfo","GroupId":2,"GroupName":"system","Value":"mac pro"},{"Id":4,"Name":"SubspaceVersion","GroupId":2,"GroupName":"system","Value":"0.1.0 alpha, April 2022"},{"Id":5,"Name":"SystemBanner","GroupId":2,"GroupName":"system","Value":""},{"Id":6,"Name":"OwnerName","GroupId":2,"GroupName":"system","Value":"jane owner"},{"Id":15,"Name":"OwnerAvatar","GroupId":2,"GroupName":"system","Value":" "}]}',
                0, ""),
            self.create_response_message(
                "get_props_4", "127.0.0.1:1234", "GET_GROUP_PROPERTIES",
                '{"Properties":[{"Id":10,"Name":"test1","GroupId":1,"GroupName":"properties","Value":"testing"}]}', 0, ""),
            self.create_response_message(
                "get_props_5", "127.0.0.1:1234", "GET_GROUP_PROPERTIES",
                '{{"Properties":[{{"Id":9,"Name":"AdminGUI.User","GroupId":4,"GroupName":"users","Value":"{pl}"}}]}}'.format(
                    pl=TestApp.to_base64_string(admin_user)), 0, ""),

            # update response
            self.create_response_message("upd_sys_prop_1", "127.0.0.1:1234", "SET_PROPERTIES_BY_ID", '{"Properties":null}', 0, ""),
            # get all properties response (after update)
            self.create_response_message(
                "get_props_6", "127.0.0.1:1234", "GET_GROUP_PROPERTIES",
                '{"Properties":[{"Id":1,"Name":"SystemName","GroupId":2,"GroupName":"system","Value":"Electric Gypsy"},{"Id":2,"Name":"SystemDescription","GroupId":2,"GroupName":"system","Value":"De-Centralize!"},{"Id":3,"Name":"SystemInfo","GroupId":2,"GroupName":"system","Value":"mac pro"},{"Id":4,"Name":"SubspaceVersion","GroupId":2,"GroupName":"system","Value":"0.1.0 alpha, April 2022"},{"Id":5,"Name":"SystemBanner","GroupId":2,"GroupName":"system","Value":""},{"Id":6,"Name":"OwnerName","GroupId":2,"GroupName":"system","Value":"jane owner"},{"Id":15,"Name":"OwnerAvatar","GroupId":2,"GroupName":"system","Value":" "}]}',
                0, ""),

            # shutdown response
            self.create_response_message("get_props_7", "127.0.0.1:1234", "SHUTDOWN", '', 0, ""),
        ]

        self.ui.admin_button.click()
        self.assertEqual(self.ui.admin_window.tab_widget.currentWidget().system_name_edit.toPlainText(),
                         "Electric Gypsie")
        self.assertEqual(self.ui.admin_window.tab_widget.currentWidget().system_description_edit.toPlainText(),
                         "De-Centralize!")
        self.assertEqual(self.ui.admin_window.tab_widget.currentWidget().version_text.text(), "0.1.0 alpha, April 2022")
        self.assertEqual(self.ui.admin_window.tab_widget.currentWidget().owner_name_edit.toPlainText(),
                         "jane owner")

        self.ui.admin_window.tab_widget.currentWidget().system_name_edit.setPlainText("Electric Gypsy")
        self.ui.admin_window.tab_widget.currentWidget().system_info_submit_button.click()

        mock_protocol.send_all.assert_any_call(
            mock.ANY, b'{"requestId":"upd_sys_prop_1","originator":"","originatorType":1,"targetType":0,"targetKey":"AdminComponent","targetAction":"SET_PROPERTIES_BY_ID","payLoadType":0,"payload":"eyJQcm9wZXJ0eU5hbWUiOiIiLCJHcm91cElkIjowLCJHcm91cE5hbWUiOiJQcm9wZXJ0aWVzIiwiUHJvcGVydGllcyI6W3siSWQiOjEsIk5hbWUiOiJTeXN0ZW1OYW1lIiwiR3JvdXBJZCI6MiwiR3JvdXBOYW1lIjoiIiwiVmFsdWUiOiJFbGVjdHJpYyBHeXBzeSJ9XX0="}')

        self.assertEqual(self.ui.admin_window.tab_widget.currentWidget().system_name_edit.toPlainText(),
                         "Electric Gypsy")
        self.assertEqual(self.ui.admin_window.tab_widget.currentWidget().system_description_edit.toPlainText(),
                         "De-Centralize!")
        self.assertEqual(self.ui.admin_window.tab_widget.currentWidget().version_text.text(), "0.1.0 alpha, April 2022")
        self.assertEqual(self.ui.admin_window.tab_widget.currentWidget().owner_name_edit.toPlainText(),
                         "jane owner")

        self.ui.shutdown_button.click()
        self.assertEqual(self.ui.statusbar.currentMessage(), "Phase: not connected")

    if __name__ == "__main__":
        unittest.main()
