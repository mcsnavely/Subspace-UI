import json
import os
from pathlib import Path
import sys
import time
import traceback


def run_client(connection, config_values, directory, visible):
    directory = Path(directory)
    with (directory / "client.log").open("w", encoding="utf-8", buffering=1) as log:
        os.dup2(log.fileno(), 1)
        os.dup2(log.fileno(), 2)
        sys.stdout = log
        sys.stderr = log
        if not visible:
            os.environ["QT_QPA_PLATFORM"] = "offscreen"
        context = None
        ui = None
        try:
            from PyQt5 import QtCore, QtWidgets, QtTest
            from application_context import ApplicationContext
            from config import AppConfig
            from utils.color_scheme import apply_color_scheme
            from view.custom_ui_components.main_control_bar import UiMainWindow

            QtCore.QSettings.setDefaultFormat(QtCore.QSettings.IniFormat)
            QtCore.QSettings.setPath(
                QtCore.QSettings.IniFormat, QtCore.QSettings.UserScope, str(directory / "settings"))
            app = QtWidgets.QApplication(["SubSpace live test"])
            app.setQuitOnLastWindowClosed(False)
            config = AppConfig(**config_values)
            apply_color_scheme(app, config.color_scheme)
            context = ApplicationContext(config=config)
            window = QtWidgets.QMainWindow()
            ui = UiMainWindow(window, context, context.message_container)
            ui.start()
            driver = UiDriver(app, window, ui, context, QtCore, QtWidgets, QtTest, directory)
            driver.wait(lambda: window.isVisible(), "startup dashboard")
            if not context.get_local_session().network_status_model.connected:
                raise RuntimeError(ui.statusbar.currentMessage())
            driver.wait(lambda: ui.client_window is not None, "Client dashboard")
            connection.send({"ok": True, "result": {
                "user_id": config.user_id, "connected": True, "pid": os.getpid()}})

            timer = QtCore.QTimer()

            def dispatch():
                if not connection.poll():
                    return
                timer.stop()
                try:
                    request = connection.recv()
                    result = driver.execute(request)
                    connection.send({"ok": True, "result": result})
                except Exception:
                    error = traceback.format_exc()
                    print(error)
                    window.grab().save(str(directory / "failure.png"))
                    connection.send({"ok": False, "error": error})
                finally:
                    timer.start(25)

            timer.timeout.connect(dispatch)
            timer.start(25)
            app.exec_()
        except Exception:
            error = traceback.format_exc()
            print(error)
            connection.send({"ok": False, "error": error})
        finally:
            if ui is not None:
                ui.startup_progress.worker.wait()
            if context is not None:
                context.close()
            connection.close()


class UiDriver:
    def __init__(self, app, window, ui, context, qt_core, qt_widgets, qt_test, directory):
        self.app = app
        self.window = window
        self.ui = ui
        self.context = context
        self.core = qt_core
        self.widgets = qt_widgets
        self.test = qt_test
        self.directory = directory
        self.completed = []
        self.notification_events = 0
        context.get_local_session().notification_model.new_notifications_received.connect(
            self.notification_event_received)
        self.requests = []
        service = context.get_service("chat_service")
        send_action = service.send_action

        def record(session_id, request_id, action, payload):
            self.requests.append(action)
            return send_action(session_id, request_id, action, payload)

        service.send_action = record
        context.get_controller("chat_controller").action_completed.connect(
            lambda *arguments: self.completed.append(arguments))

    def wait(self, condition, description, timeout=20):
        deadline = time.monotonic() + timeout
        while not condition():
            if time.monotonic() >= deadline:
                raise TimeoutError(f"Timed out waiting for {description}; "
                                   f"dashboard: {self.ui.statusbar.currentMessage()}")
            self.test.QTest.qWait(25)

    def notification_event_received(self):
        self.notification_events += 1

    def invitation_items(self, dashboard, room_id):
        matches = []
        for index in range(dashboard.notif_list.count()):
            item = dashboard.notif_list.item(index)
            try:
                metadata = json.loads(item.message)
            except json.JSONDecodeError:
                continue
            if isinstance(metadata, dict) and metadata.get("type") == "chat_invite" and \
                    str(metadata.get("roomId")) == room_id:
                matches.append((item, metadata))
        return matches

    def invitation(self, request):
        room_id = request["room_id"]
        browser = self.ui.client_window.system_browser
        tab = browser.remote_systems_tab_group.currentWidget()
        dashboard = self.ui.notif_window
        self.wait(lambda: len(self.invitation_items(dashboard, room_id)) == 1,
                  "one chat invitation in the main dashboard", timeout=35)
        item, metadata = self.invitation_items(dashboard, room_id)[0]
        assert metadata["roomName"] == request["room_name"]
        assert str(metadata["createdByUserId"]) == request["owner_id"]
        assert metadata["ownerName"] == request["owner_name"]
        assert set(metadata["actions"]) == {"JOIN_ROOM", "IGNORE_ROOM_INVITE"}
        if request.get("require_event"):
            self.wait(lambda: self.notification_events > 0, "automatic notification event delivery")
        if request["action"] == "invitation":
            return {"id": str(item.id), "metadata": metadata}

        self.ui.client_window.tab_widget.setCurrentWidget(browser)
        button = next(button for button in browser.button_bar.findChildren(self.widgets.QPushButton)
                      if button.text() == "Notifications")
        self.click(button)
        notifications = tab.notifications.notifications_dash
        self.wait(lambda: len(self.invitation_items(notifications, room_id)) == 1,
                  "invitation in the Client Notifications view")
        selected, _ = self.invitation_items(notifications, room_id)[0]
        notifications.notif_list.scrollToItem(selected)
        self.test.QTest.mouseClick(
            notifications.notif_list.viewport(), self.core.Qt.LeftButton,
            pos=notifications.notif_list.visualItemRect(selected).center())
        self.wait(lambda: notifications.join_chat_room_button.isVisible() and
                  notifications.ignore_chat_invite_button.isVisible(), "Join and Ignore controls")
        assert json.loads(notifications.text_area.toPlainText()) == metadata
        notification_id = str(selected.id)
        join = request["action"] == "join_invitation"
        result = self.chat_action(
            "JOIN_ROOM" if join else "IGNORE_ROOM_INVITE",
            lambda: self.click(notifications.join_chat_room_button if join
                               else notifications.ignore_chat_invite_button))
        assert result == room_id
        self.wait(lambda: all(
            str(entry.id) != notification_id
            for entry in self.context.get_local_session().notification_model.contents),
            "server-confirmed removal of the handled invitation")
        self.wait(lambda: not self.invitation_items(dashboard, room_id) and
                  not self.invitation_items(notifications, room_id),
                  "handled invitation removed from both notification lists")
        if join:
            self.wait(lambda: tab.chat.isVisible() and tab.chat.send_button.isEnabled() and
                      tab.chat.rooms_list.currentItem() is not None and
                      tab.chat.rooms_list.currentItem().room_key == room_id,
                      "automatic navigation to the joined room")
            assert tab.chat.active_room_label.text() == request["room_name"]
        else:
            assert tab.notifications.isVisible()
            assert all(str(room["id"]) != room_id
                       for room in tab.chat.session.chat_model.joined_rooms)
        return notification_id

    def click(self, button):
        if not button.isEnabled() or not button.isVisible():
            raise RuntimeError(f"Button unavailable: {button.text()}")
        self.test.QTest.mouseClick(button, self.core.Qt.LeftButton)

    def chat_view(self):
        client = self.ui.client_window
        client.tab_widget.setCurrentWidget(client.system_browser)
        browser = client.system_browser
        button = next(button for button in browser.button_bar.findChildren(self.widgets.QPushButton)
                      if button.text() == "Chat")
        self.click(button)
        return browser.remote_systems_tab_group.currentWidget().chat

    def chat_action(self, action, trigger):
        offset = len(self.completed)
        trigger()
        self.wait(lambda: any(result[1] == action for result in self.completed[offset:]), action)
        response = next(result for result in self.completed[offset:] if result[1] == action)
        if response[3] != "OK":
            raise RuntimeError(f"{action} failed: {response[3]} {response[4]}")
        return response[2]

    def text_dialog(self, button, text):
        errors = []

        def accept():
            try:
                dialog = self.app.activeModalWidget()
                if not isinstance(dialog, self.widgets.QInputDialog):
                    raise RuntimeError("Expected a text input dialog")
                line = dialog.findChild(self.widgets.QLineEdit)
                line.selectAll()
                self.test.QTest.keyClicks(line, text)
                buttons = dialog.findChild(self.widgets.QDialogButtonBox)
                self.click(buttons.button(self.widgets.QDialogButtonBox.Ok))
            except Exception:
                errors.append(traceback.format_exc())
                dialog = self.app.activeModalWidget()
                if dialog is not None:
                    dialog.reject()

        self.core.QTimer.singleShot(0, accept)
        self.click(button)
        if errors:
            raise RuntimeError(errors[0])

    def execute(self, request):
        action = request["action"]
        if action in {"invitation", "join_invitation", "ignore_invitation"}:
            return self.invitation(request)
        if action == "shutdown":
            self.app.quit()
            return None
        if action == "screenshot":
            destination = self.directory / "dashboard.png"
            if not self.window.grab().save(str(destination)):
                raise RuntimeError(f"Cannot save screenshot: {destination}")
            return str(destination)
        if action == "status":
            expected = request["expected"]
            controller = self.context.get_controller("main_controller")
            controller.request_system_status()
            self.wait(lambda: controller.system_status_model.contents == expected,
                      f"server counts {expected}")
            self.wait(lambda: {
                "connectedUsers": int(self.ui.connected_users_value.text()),
                "loggedInUsers": int(self.ui.logged_in_users_value.text()),
                "notLoggedInUsers": int(self.ui.not_logged_in_users_value.text()),
            } == expected, "rendered server counts")
            return expected
        if action == "hide_chat":
            browser = self.ui.client_window.system_browser
            browser.remote_systems_tab_group.currentWidget().select_content("Welcome")
            return None
        if action == "cached_messages":
            model = self.context.get_local_session().chat_model
            expected = request["expected"]
            self.wait(lambda: [
                {"fromUserId": str(message["fromUserId"]), "message": message["message"]}
                for message in model.messages_for_room(request["room_id"])
            ] == expected, "pushed messages cached without opening the room")
            return expected
        if action == "no_polling":
            self.wait(lambda: self.context.get_local_session().chat_model.push_enabled,
                      "confirmed push capabilities")
            self.test.QTest.qWait(3500)
            assert "GET_MESSAGES" not in self.requests
            assert "GET_ROOM_MESSAGES_WITH_READ_POSITION" not in self.requests
            return True
        view = self.chat_view()
        self.wait(lambda: view.session.chat_model.push_enabled, "push enabled")
        if action == "open_room":
            view.select_room(request["room_id"])
            self.wait(lambda: view.send_button.isEnabled(), "recovered room selection")
            return None
        if action == "create_room":
            room_id = self.chat_action(
                "START_ROOM", lambda: self.text_dialog(view.new_room_button, request["name"]))
            self.wait(lambda: view.send_button.isEnabled(), "created room selection")
            return room_id
        if action == "invite":
            wanted = set(request["user_ids"])
            self.wait(lambda: wanted.issubset({
                str(user["id"]) for user in view.session.users_model.contents or []
            }), "registered users")
            errors = []

            def accept_invitation():
                try:
                    dialog = self.app.activeModalWidget()
                    if not isinstance(dialog, self.widgets.QDialog):
                        raise RuntimeError("Expected invite dialog")
                    users = dialog.findChild(self.widgets.QListWidget)
                    selected = set()
                    for index in range(users.count()):
                        item = users.item(index)
                        user_id = item.data(self.core.Qt.UserRole)
                        if user_id in wanted:
                            item.setSelected(True)
                            selected.add(user_id)
                    if selected != wanted:
                        raise RuntimeError(f"Missing invitees: {wanted - selected}")
                    buttons = dialog.findChild(self.widgets.QDialogButtonBox)
                    self.click(buttons.button(self.widgets.QDialogButtonBox.Ok))
                except Exception:
                    errors.append(traceback.format_exc())
                    dialog = self.app.activeModalWidget()
                    if dialog is not None:
                        dialog.reject()

            def trigger():
                self.core.QTimer.singleShot(0, accept_invitation)
                self.click(view.invite_users_button)
                if errors:
                    raise RuntimeError(errors[0])

            self.chat_action("INVITE_TO_ROOM", trigger)
            return None
        if action == "join_room":
            room_id = self.chat_action(
                "JOIN_ROOM", lambda: self.text_dialog(view.join_room_button, request["room_id"]))
            self.wait(lambda: view.send_button.isEnabled(), "joined room selection")
            return room_id
        if action == "send":
            self.wait(lambda: view.send_button.isEnabled(), "chat composer")
            view.message_input.setFocus()
            self.test.QTest.keyClicks(view.message_input, request["message"])
            self.chat_action("SEND_MESSAGE", lambda: self.click(view.send_button))
            self.wait(lambda: view.message_input.text() == "", "server-confirmed composer clearing")
            return None
        if action == "messages":
            expected = request["expected"]

            def received():
                messages = view.session.chat_model.messages_for_room(request["room_id"])
                actual = [{"fromUserId": str(message["fromUserId"]), "message": message["message"]}
                          for message in messages]
                rendered = [view.messages_list.item(index).text()
                            for index in range(view.messages_list.count())]
                return actual == expected and len(rendered) == len(expected) and all(
                    text.endswith("\n" + message["message"])
                    for text, message in zip(rendered, expected))

            self.wait(received, "all messages in order, with sender IDs and rendered text")
            return expected
        raise ValueError(f"Unknown UI command: {action}")
