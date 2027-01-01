# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import json
import logging
import os
from pathlib import Path
import sys
import threading
import time
import traceback

from utils.byte_size import format_byte_size


NOTIFICATION_DELIVERY_TIMEOUT = 65  # Allow two 30-second server watcher cycles plus scheduling slack.


def run_client(connection, config_values, directory, visible, ui_version=None):
    directory = Path(directory)
    with (directory / "client.log").open("a", encoding="utf-8", buffering=1) as log:
        os.dup2(log.fileno(), 1)
        os.dup2(log.fileno(), 2)
        sys.stdout = log
        sys.stderr = log
        logging.basicConfig(stream=log, level=logging.INFO)
        logging.getLogger(
            "view.custom_ui_components.remote_client.views.chat_view").setLevel(logging.DEBUG)
        if not visible:
            os.environ["QT_QPA_PLATFORM"] = "offscreen"
        context = None
        ui = None
        try:
            from PyQt6 import QtCore, QtWidgets, QtTest
            from application_context import ApplicationContext
            from config import AppConfig
            from utils.color_scheme import apply_color_scheme
            from utils.window_placement import WindowPlacementManager
            from view.custom_ui_components.main_control_bar import UiMainWindow
            if ui_version is not None:
                import controller.services.session.remote_session as remote_session
                remote_session.UI_VERSION = ui_version

            QtCore.QSettings.setDefaultFormat(QtCore.QSettings.Format.IniFormat)
            QtCore.QSettings.setPath(
                QtCore.QSettings.Format.IniFormat, QtCore.QSettings.Scope.UserScope, str(directory / "settings"))
            app = QtWidgets.QApplication(["SubSpace live test"])
            app.setQuitOnLastWindowClosed(False)
            config = AppConfig(**config_values)
            apply_color_scheme(app, config.color_scheme)
            context = ApplicationContext(config=config)
            window_placement = WindowPlacementManager(
                app, QtCore.QSettings(str(directory / "window_placement.ini"), QtCore.QSettings.Format.IniFormat))
            window = QtWidgets.QMainWindow()
            window_placement.center_popups_on(window)
            ui = UiMainWindow(window, context, context.message_container,
                              config_path=directory / "subspace.properties")
            ui.start()
            driver = UiDriver(app, window, ui, context, QtCore, QtWidgets, QtTest, directory)
            driver.wait(lambda: window.isVisible(), "startup dashboard")
            if not context.get_local_session().network_status_model.connected:
                raise RuntimeError(ui.statusbar.currentMessage())
            driver.wait(lambda: ui.client_window is not None, "Client dashboard")
            assert ui.client_window.tab_widget.currentWidget() is ui.client_window.system_browser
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
            app.exec()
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
        self.notification_pushes = []
        context.get_controller("event_controller").add_event_listener(
            "NOTIFICATIONS", self.record_notification_push)
        context.get_local_session().notification_model.new_notifications_received.connect(
            self.notification_event_received)
        self.requests = []
        self.addressed_polls = []
        self.addressed_requests = []
        self.message_alerts = 0
        self.message_errors = []
        self.room_kick_events = []
        self.room_deletion_events = []
        session = context.get_local_session()
        messaging = context.get_controller("messaging_controller")
        messaging.addressed_poll_completed.connect(
            lambda session_id, count: self.addressed_polls.append((time.monotonic(), count)))
        messaging.read_tracking_error.connect(lambda session_id, error: self.message_errors.append(error))
        session.notification_model.new_notifications_received.connect(self.record_message_alert)
        message_service = context.get_service("messaging_service")
        poll_messages = message_service.get_unread_addressed_message_ids

        def record_poll(session_id, request_id):
            self.addressed_requests.append(time.monotonic())
            return poll_messages(session_id, request_id)

        message_service.get_unread_addressed_message_ids = record_poll
        service = context.get_service("chat_service")
        send_action = service.send_action

        def record(session_id, request_id, action, payload):
            self.requests.append(action)
            return send_action(session_id, request_id, action, payload)

        service.send_action = record
        context.get_controller("chat_controller").action_completed.connect(
            lambda *arguments: self.completed.append(arguments))
        context.get_controller("chat_controller").room_kicked.connect(
            lambda session_id, room_id: self.room_kick_events.append((session_id, room_id)))
        context.get_controller("chat_controller").room_deleted.connect(
            lambda session_id, room_id: self.room_deletion_events.append((session_id, room_id)))

    def record_message_alert(self):
        if self.context.get_local_session().notification_model.temporary_alert is not None:
            self.message_alerts += 1

    def user_notification_dashboard(self):
        client = self.ui.client_window
        browser = client.system_browser
        client.tab_widget.setCurrentWidget(browser)
        button = next(button for button in browser.button_bar.findChildren(self.widgets.QPushButton)
                      if button.text() == "Notifications")
        self.click(button)
        return browser.remote_systems_tab_group.currentWidget().notifications.notifications_dash

    def user_notifications(self, request):
        action = request["action"]
        session = self.context.get_local_session()
        if action == "notification_push_snapshot":
            return list(self.notification_pushes)
        if action == "notification_push_quiet":
            self.test.QTest.qWait(request.get("duration_ms", 14000))
            assert len(self.notification_pushes) == request["baseline"], self.notification_pushes
            return list(self.notification_pushes)
        if action == "notification_prepare":
            self.ui.notif_window.hide()
            self.ui.client_window.system_browser.remote_systems_tab_group.currentWidget().select_content("Welcome")
            self.user_notification_event_offset = self.notification_events
            return None
        if action == "notification_toolbar":
            dashboard = self.ui.notif_window
            dashboard.notif_list.setCurrentRow(-1)
            dashboard.show()
            self.app.processEvents()
            buttons = (
                dashboard.compose_button,
                dashboard.delete_button,
                dashboard.mark_unread_button,
                dashboard.refresh_button,
            )
            result = {
                "tooltips": [button.toolTip() for button in buttons[:3]],
                "button_sizes": [(button.width(), button.height()) for button in buttons],
                "icons": [not button.icon().isNull() for button in buttons],
                "icon_sizes": [
                    (button.iconSize().width(), button.iconSize().height()) for button in buttons],
                "refresh_icon_size": (
                    dashboard.refresh_button.iconSize().width(),
                    dashboard.refresh_button.iconSize().height()),
                "refresh_icon": not dashboard.refresh_button.icon().isNull(),
                "content_read_only": dashboard.text_area.isReadOnly(),
                "delete_hidden_without_selection": dashboard.delete_button.isHidden(),
                "mark_unread_hidden_without_selection": dashboard.mark_unread_button.isHidden(),
                "below_content": all(
                    button.geometry().top() >= dashboard.text_area.geometry().bottom()
                    for button in buttons if button.isVisible()),
                "aligned": (
                    max(button.y() for button in buttons if button.isVisible())
                    - min(button.y() for button in buttons if button.isVisible()) <= 1),
            }
            dashboard.hide()
            return result
        if action == "notification_send":
            if request.get("surface", "dashboard") == "client":
                dashboard = self.user_notification_dashboard()
            else:
                dashboard = self.ui.notif_window
                dashboard.show()
            self.click(dashboard.compose_button)
            dialog = dashboard.compose_dialog
            wanted = {int(user_id): status for user_id, status in request["recipients"].items()}
            self.wait(lambda: dialog.recipients.count() >= len(wanted) and dialog.send_button.isEnabled(),
                      "notification recipient picker")
            selected = set()
            for index in range(dialog.recipients.count()):
                item = dialog.recipients.item(index)
                user_id = item.data(self.core.Qt.ItemDataRole.UserRole)
                if user_id in wanted:
                    assert f"; {wanted[user_id].lower()})" in item.text(), item.text()
                    dialog.recipients.scrollToItem(item)
                    self.test.QTest.mouseClick(
                        dialog.recipients.viewport(), self.core.Qt.MouseButton.LeftButton,
                        pos=self.core.QPoint(8, dialog.recipients.visualItemRect(item).center().y()))
                    assert item.checkState() == self.core.Qt.CheckState.Checked
                    selected.add(user_id)
            assert selected == set(wanted)
            self.test.QTest.keyClicks(dialog.subject, request["subject"])
            dialog.message.setPlainText(request["message"])
            self.click(dialog.send_button)
            self.wait(lambda: not dialog.isVisible(), "server-confirmed notification send closes compose popup")
            assert dialog.subject.text() == ""
            assert dialog.message.toPlainText() == ""
            return None

        def matching():
            return [notification for notification in session.notification_model.contents
                    if notification.subject == request["subject"]]

        if action in {"notification_absent", "notification_refresh"}:
            updates = []

            def updated():
                updates.append(True)

            session.notification_model.notification_model_changed.connect(updated)
            try:
                self.ui.notif_window.show()
                self.app.processEvents()
                self.click(self.ui.refresh_notifications_button)
                self.wait(lambda: updates, "notification refresh")
            finally:
                session.notification_model.notification_model_changed.disconnect(updated)
            if action == "notification_absent":
                assert not matching()
                self.ui.notif_window.hide()
                return None
        elif action == "notification_received":
            self.wait(lambda: len(matching()) == 1 and (not request.get("require_event") or
                      self.notification_events > self.user_notification_event_offset),
                      "automatic user notification delivery", timeout=NOTIFICATION_DELIVERY_TIMEOUT)
        else:
            self.wait(lambda: len(matching()) == 1, "notification in the client model")
        assert len(matching()) == 1
        notification = matching()[0]
        notification_id = str(notification.id)
        assert notification_id == str(request["notification_id"])
        assert notification.message == request["message"]
        assert str(notification.from_name) == request["sender_id"]
        if action in {"notification_read", "notification_mark_unread", "notification_delete"}:
            dashboard = self.user_notification_dashboard()
            self.wait(lambda: any(str(dashboard.notif_list.item(index).id) == notification_id
                                 for index in range(dashboard.notif_list.count())),
                      "notification in Client Notifications")
            item = next(dashboard.notif_list.item(index) for index in range(dashboard.notif_list.count())
                        if str(dashboard.notif_list.item(index).id) == notification_id)
            dashboard.notif_list.scrollToItem(item)
            self.test.QTest.mouseClick(
                dashboard.notif_list.viewport(), self.core.Qt.MouseButton.LeftButton,
                pos=dashboard.notif_list.visualItemRect(item).center())
            self.wait(lambda: dashboard.text_area.toPlainText() == request["message"],
                      "notification body displayed")
            assert dashboard.text_area.isReadOnly()
            assert dashboard.delete_button.isVisible()
            assert dashboard.mark_unread_button.isVisible()
            self.wait(lambda: len(matching()) == 1 and matching()[0].unread is False,
                      "notification marked read")
            if action == "notification_mark_unread":
                self.click(dashboard.mark_unread_button)
                self.wait(lambda: len(matching()) == 1 and matching()[0].unread is True,
                          "notification marked unread")
            elif action == "notification_delete":
                self.click(dashboard.delete_button)
                self.wait(lambda: not matching(), "recipient notification deleted")
                self.wait(lambda: all(str(dashboard.notif_list.item(index).id) != notification_id
                                     for index in range(dashboard.notif_list.count())),
                          "deleted notification removed from list")
                return notification_id
        else:
            self.wait(lambda: any(str(self.ui.notif_window.notif_list.item(index).id) == notification_id
                                 for index in range(self.ui.notif_window.notif_list.count())),
                      "notification rendered in dashboard")
            if "unread" in request:
                self.wait(lambda: len(matching()) == 1 and matching()[0].unread is request["unread"],
                          "expected notification read state")
        return {"id": notification_id, "unread": matching()[0].unread}

    def addressed_messages(self, request):
        session = self.context.get_local_session()
        controller = self.context.get_controller("messaging_controller")
        if request["action"] == "addressed_post":
            view = self.ui.client_window.system_browser.remote_systems_tab_group.currentWidget().messaging
            controller.add_message(session.id, "42", session.user_id, request["title"], "Poll test body",
                                   recipient_ids=request["recipients"], is_private=request.get("private", False),
                                   thread_id="7")
            self.wait(lambda: any(message["title"] == request["title"]
                                 for message in session.messages_model.contents or []),
                      "posted addressed message")
            return next(message["id"] for message in session.messages_model.contents
                        if message["title"] == request["title"])
        if request["action"] == "addressed_disconnect":
            session.disconnect()
            offset = len(self.addressed_requests)
            self.test.QTest.qWait(request["wait_ms"])
            assert len(self.addressed_requests) == offset
            assert session.notification_model.temporary_alert is None
            return {"requests": offset, "alerts": self.message_alerts}
        if request["action"] == "addressed_dismiss":
            dashboard = self.ui.notif_window
            self.wait(lambda: any(str(dashboard.notif_list.item(index).id).startswith("local:")
                                 for index in range(dashboard.notif_list.count())), "temporary notification")
            item = next(dashboard.notif_list.item(index) for index in range(dashboard.notif_list.count())
                        if str(dashboard.notif_list.item(index).id).startswith("local:"))
            dashboard.notif_list.setCurrentItem(item)
            assert dashboard.delete_button.toolTip() == "Dismiss notification"
            self.click(dashboard.delete_button)
            self.wait(lambda: session.notification_model.temporary_alert is None, "dismissed alert")
            return None
        if request["action"] == "addressed_read":
            controller.mark_message_read(session.id, str(request["message_id"]))
            self.wait(lambda: str(request["message_id"]) not in {
                str(entry) for ids in (session.messages_model.unread_by_topic or {}).values() for entry in ids
            }, "confirmed message read")
        offset = len(self.addressed_polls)
        if request.get("wait_polls"):
            self.wait(lambda: len(self.addressed_polls) >= offset + request["wait_polls"], "periodic message polls")
        self.wait(lambda: self.addressed_polls and self.addressed_polls[-1][1] == request["count"],
                  "expected addressed unread count")
        assert self.message_alerts == request["alerts"]
        assert not self.message_errors, self.message_errors
        if "poll_interval_seconds" in request:
            # Board-change pushes poll immediately by design, so check the periodic timer itself.
            timer = controller._MessagingController__poll_timers[session.id]
            assert timer.isActive() and timer.interval() == request["poll_interval_seconds"] * 1000
        alert = session.notification_model.temporary_alert
        if alert is not None:
            self.wait(lambda: any(str(self.ui.notif_window.notif_list.item(index).id).startswith("local:")
                                 for index in range(self.ui.notif_window.notif_list.count())),
                      "rendered temporary message alert")
        return {"count": self.addressed_polls[-1][1], "alerts": self.message_alerts,
                "polls": len(self.addressed_polls), "temporary": alert.message if alert else None}

    def wait(self, condition, description, timeout=20):
        deadline = time.monotonic() + timeout
        while not condition():
            if time.monotonic() >= deadline:
                raise TimeoutError(f"Timed out waiting for {description}; "
                                   f"dashboard: {self.ui.statusbar.currentMessage()}")
            self.test.QTest.qWait(25)

    def wait_until_geometry_settles(self, widget, quiet_seconds=0.3):
        # The offscreen platform applies its own adjustments to a window that hangs off the screen
        # asynchronously, so wait until the geometry has stopped changing.
        last = widget.geometry().getRect()
        changed_at = time.monotonic()

        def settled():
            nonlocal last, changed_at
            current = widget.geometry().getRect()
            if current != last:
                last, changed_at = current, time.monotonic()
            return time.monotonic() - changed_at >= quiet_seconds

        self.wait(settled, "dashboard geometry to settle")

    def notification_event_received(self):
        self.notification_events += 1

    def record_notification_push(self, event):
        from utils.utilities import decode_and_parse

        payload = decode_and_parse(event["data"])
        self.notification_pushes.append(len(payload["notifications"]))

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
            notifications.notif_list.viewport(), self.core.Qt.MouseButton.LeftButton,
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

    def click_sidebar(self, title):
        client = self.ui.client_window
        navigation = client.navigation_list
        item = navigation.findItems(title, self.core.Qt.MatchFlag.MatchExactly)[0]
        if not item.flags() & self.core.Qt.ItemFlag.ItemIsEnabled or item.isHidden():
            raise RuntimeError(f"Button unavailable: {title}")
        self.test.QTest.mouseClick(navigation.viewport(), self.core.Qt.MouseButton.LeftButton,
                                   pos=navigation.visualItemRect(item).center())

    def click(self, button):
        label = button.accessibleName() or button.toolTip() or button.text() or button.objectName()
        client = self.ui.client_window
        if not button.isVisible() and self.ui.status_window.isAncestorOf(button):
            self.ui.status_action.trigger()
            self.wait(button.isVisible, f"status popover showing {label}")
        if client is not None and any(button is bar_button
                                      for bar_button in client.system_browser.button_bar.buttons.values()):
            from view.custom_ui_components.remote_client.remote_client_widget import NAVIGATION_ITEMS
            titles = {bar_label: title for title, bar_label in NAVIGATION_ITEMS}
            if button.text() in titles:
                # The sidebar replaced the visible button bar; drive the same view through it.
                self.click_sidebar(titles[button.text()])
                return
        if button.isEnabled():
            try:
                self.wait(button.isVisible, f"visible button {label}", timeout=3)
            except TimeoutError:
                pass
        if not button.isEnabled() or not button.isVisible():
            raise RuntimeError(f"Button unavailable: {label}")
        # Newly shown views apply their layout on a posted event; clicking a
        # zero-sized button would miss, so let pending layout settle first.
        self.wait(lambda: not button.size().isEmpty(), f"laid-out button {label}")
        self.test.QTest.mouseClick(button, self.core.Qt.MouseButton.LeftButton)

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
                self.click(buttons.button(self.widgets.QDialogButtonBox.StandardButton.Ok))
            except Exception:
                errors.append(traceback.format_exc())
                dialog = self.app.activeModalWidget()
                if dialog is not None:
                    dialog.reject()

        self.core.QTimer.singleShot(0, accept)
        self.click(button)
        if errors:
            raise RuntimeError(errors[0])

    def message_board(self, request):
        client = self.ui.client_window
        browser = client.system_browser
        tab = browser.remote_systems_tab_group.currentWidget()
        view = tab.messaging
        controller = self.context.get_controller("messaging_controller")
        action = request["action"]

        def topic_named(name):
            return next((view.topics_list.item(index) for index in range(view.topics_list.count())
                         if view.topics_list.item(index).text() == name), None)

        if action in {"board_edit_topic", "board_delete_topic", "board_submit_message", "board_read_message"}:
            client.tab_widget.setCurrentWidget(browser)
            self.click(next(button for button in browser.button_bar.findChildren(self.widgets.QPushButton)
                            if button.text() == "Messaging"))
            topic = request["topic"]
            self.wait(lambda: topic_named(topic) is not None, f"topic {topic}")
            topic_id = topic_named(topic).data(self.core.Qt.ItemDataRole.UserRole)
            view.topics_list.setCurrentItem(topic_named(topic))
            if action == "board_edit_topic":
                self.click(view.edit_topic_button)
                dialog = view.edit_topic_dialog
                assert dialog.name_input.text() == topic
                dialog.name_input.selectAll()
                self.test.QTest.keyClicks(dialog.name_input, request["name"])
                self.click(dialog.ok_button)
                self.wait(lambda: topic_named(request["name"]) is not None and topic_named(topic) is None,
                          "renamed topic from server")
                return topic_named(request["name"]).data(self.core.Qt.ItemDataRole.UserRole)
            if action == "board_delete_topic":
                self.click(view.remove_topic_button)
                self.wait(lambda: topic_named(topic) is None, "topic removed from server list")
                return topic_id

            operation = request.get("operation")
            if "message_id" in request:
                def message_item():
                    return next((view.messages_list.item(index) for index in range(view.messages_list.count())
                                 if view.messages_list.item(index).data(self.core.Qt.ItemDataRole.UserRole)["id"] ==
                                 request["message_id"]), None)

                def message_ready():
                    # After an edit the list still holds the old body until the server's refresh rebuilds it.
                    item = message_item()
                    return item is not None and (action != "board_read_message" or
                                                 item.data(self.core.Qt.ItemDataRole.UserRole).get("body") ==
                                                 request["body"])

                self.wait(message_ready, "message in selected topic")
                item = message_item()
                view.messages_list.scrollToItem(item)
                self.test.QTest.mouseClick(
                    view.messages_list.viewport(), self.core.Qt.MouseButton.LeftButton,
                    pos=view.messages_list.visualItemRect(item).center())
            if action == "board_read_message":
                self.wait(lambda: view.message_content.toPlainText() == request["body"], "rendered message body")
                if "post_count" in request:
                    count = request["post_count"]
                    assert view.threads_tree.currentItem().text(1) == str(count)
                    assert view.post_position.text() == f"Post {view.messages_list.currentRow() + 1} of {count}"
                    assert view.post_avatar.isVisible() and view.post_avatar.text() == "L"
                return {"from": view.message_author.text(), "to": view.message_recipients.text()}

            self.click({"new": view.new_message_button, "reply": view.reply_message_button,
                        "edit": view.edit_message_button}[operation])
            dialog = view.new_message_dialog
            assert dialog.isVisible()
            if "prefill" in request:
                assert [dialog.title_input.text(), dialog.body_input.toPlainText()] == request["prefill"]
            if "recipients" in request or "reply_to" in request:
                self.wait(lambda: dialog.recipients_status_label.text() != "Loading recipients...",
                          "message recipient picker")
            if "reply_to" in request:
                assert dialog.recipients() == [request["reply_to"]]
            for user_id in request.get("recipients", []):
                recipient = next(dialog.recipients_list.item(index)
                                 for index in range(dialog.recipients_list.count())
                                 if str(dialog.recipients_list.item(index).data(self.core.Qt.ItemDataRole.UserRole)) == user_id)
                dialog.recipients_list.scrollToItem(recipient)
                self.test.QTest.mouseClick(dialog.recipients_list.viewport(), self.core.Qt.MouseButton.LeftButton,
                                           self.core.Qt.KeyboardModifier.ControlModifier,
                                           dialog.recipients_list.visualItemRect(recipient).center())
            for field, text in ((dialog.title_input, request["title"]), (dialog.body_input, request["body"])):
                field.selectAll()
                self.test.QTest.keyClicks(field, text)
            self.click(dialog.save_button)
            self.wait(lambda: not dialog.isVisible(), "message dialog closes")

            def saved_message():
                return next((message for message in view.session.messages_model.contents or []
                             if message["title"] == request["title"] and message["body"] == request["body"]), None)

            self.wait(saved_message, "saved message returned by server")
            return saved_message()["id"]

        if request["action"] == "board_create_topic":
            client.tab_widget.setCurrentWidget(browser)
            button = next(button for button in browser.button_bar.findChildren(self.widgets.QPushButton)
                          if button.text() == "Messaging")
            self.click(button)
            self.wait(lambda: view.isVisible(), "message-board view")
            self.click(view.new_topic_button)
            self.test.QTest.keyClicks(view.add_topic_dialog.name_input, request["name"])
            self.click(view.add_topic_dialog.ok_button)
            self.wait(lambda: any(view.topics_list.item(index).text() == request["name"]
                                  for index in range(view.topics_list.count())),
                      "new topic in message-board list")
            return [view.topics_list.item(index).text() for index in range(view.topics_list.count())]
        if request["action"] == "board_remove":
            client.tab_widget.setCurrentWidget(browser)
            self.click(next(button for button in browser.button_bar.findChildren(self.widgets.QPushButton)
                            if button.text() == "Messaging"))
            self.wait(lambda: any(view.topics_list.item(index).text() == request["topic"]
                                  for index in range(view.topics_list.count())), "topic to remove message from")
            loaded = []
            def topic_loaded():
                loaded.append(True)
            view.session.messages_model.messages_model_changed.connect(topic_loaded)
            try:
                view.topics_list.clearSelection()
                view.topics_list.setCurrentItem(next(
                    view.topics_list.item(index) for index in range(view.topics_list.count())
                    if view.topics_list.item(index).text() == request["topic"]))
                self.wait(lambda: loaded, "message-board topic refresh")
            finally:
                view.session.messages_model.messages_model_changed.disconnect(topic_loaded)
            self.wait(lambda: any(view.threads_tree.topLevelItem(index).text(0) == request["thread"]
                                  for index in range(view.threads_tree.topLevelItemCount())), "message thread")
            view.threads_tree.setCurrentItem(next(
                view.threads_tree.topLevelItem(index) for index in range(view.threads_tree.topLevelItemCount())
                if view.threads_tree.topLevelItem(index).text(0) == request["thread"]))
            self.wait(lambda: any(view.messages_list.item(index).data(self.core.Qt.ItemDataRole.UserRole)["id"] ==
                                  request["message_id"] for index in range(view.messages_list.count())),
                      "message to remove")
            view.messages_list.setCurrentItem(next(
                view.messages_list.item(index) for index in range(view.messages_list.count())
                if view.messages_list.item(index).data(self.core.Qt.ItemDataRole.UserRole)["id"] == request["message_id"]))
            updated = []
            def changed():
                updated.append(True)
            view.session.messages_model.messages_model_changed.connect(changed)
            try:
                self.click(view.remove_message_button)
                if request.get("rejected"):
                    self.wait(lambda: view.message_delete_error_dialog is not None and
                              view.message_delete_error_dialog.isVisible(), "message removal rejection")
                    error = view.message_delete_error_dialog.informativeText()
                    view.message_delete_error_dialog.close()
                    view.message_delete_error_dialog = None
                    return error
                self.wait(lambda: updated, "message removal refresh")
                if "remains" in request:
                    self.wait(lambda: any(
                        view.messages_list.item(index).data(self.core.Qt.ItemDataRole.UserRole)["id"] == request["message_id"]
                        for index in range(view.messages_list.count())) == request["remains"],
                        "message visibility after removal")
            finally:
                view.session.messages_model.messages_model_changed.disconnect(changed)
            return None
        if request["action"] == "board_live":
            # Waits for server-pushed board changes; this action never requests a refresh itself.
            if request.get("open_topic"):
                client.tab_widget.setCurrentWidget(browser)
                self.click(next(button for button in browser.button_bar.findChildren(self.widgets.QPushButton)
                                if button.text() == "Messaging"))
                self.wait(lambda: topic_named(request["open_topic"]) is not None, "topic to open")
                view.topics_list.setCurrentItem(topic_named(request["open_topic"]))
                self.wait(lambda: view.messages_list.count() > 0, "opened topic messages")
            if request.get("topic"):
                self.wait(lambda: topic_named(request["topic"]) is not None, "pushed topic " + request["topic"])
            if request.get("absent_topic"):
                self.wait(lambda: topic_named(request["absent_topic"]) is None,
                          "pushed topic removal " + request["absent_topic"])
            if request.get("message"):
                self.wait(lambda: any(view.messages_list.item(index).data(self.core.Qt.ItemDataRole.UserRole)["title"] ==
                                      request["message"] for index in range(view.messages_list.count())),
                          "pushed message " + request["message"])
            return [view.topics_list.item(index).text() for index in range(view.topics_list.count())]
        if request["action"] == "board_snapshot":
            tab.select_content("Welcome")
            self.wait(lambda: view.topics_list.count() == 2, "message-board topics")
            # Fetch while hidden to verify automatic selection does not acknowledge reads.
            selected = view.topics_list.currentItem()
            if selected is None or str(selected.data(self.core.Qt.ItemDataRole.UserRole)) != request["topic_id"]:
                topic = next(view.topics_list.item(index) for index in range(view.topics_list.count())
                             if str(view.topics_list.item(index).data(self.core.Qt.ItemDataRole.UserRole)) ==
                             request["topic_id"])
                view.topics_list.setCurrentItem(topic)
            self.wait(lambda: view.messages_list.count() == 2, "hidden message-board messages")
            updates = []
            def updated():
                updates.append(True)
            view.session.messages_model.unread_state_changed.connect(updated)
            try:
                controller.get_unread_message_ids(view.session.id)
                self.wait(lambda: updates, "fresh unread snapshot")
            finally:
                view.session.messages_model.unread_state_changed.disconnect(updated)
        elif request["action"] == "board_open":
            client.tab_widget.setCurrentWidget(browser)
            button = next(button for button in browser.button_bar.findChildren(self.widgets.QPushButton)
                          if button.text() == "Messaging")
            self.click(button)
            self.wait(lambda: view.isVisible(), "message-board view")
        elif request["action"] == "board_select":
            if request.get("thread"):
                thread = next(view.threads_tree.topLevelItem(index)
                              for index in range(view.threads_tree.topLevelItemCount())
                              if view.threads_tree.topLevelItem(index).text(0) == request["thread"])
                view.threads_tree.setCurrentItem(thread)
            message = next(view.messages_list.item(index) for index in range(view.messages_list.count())
                           if view.messages_list.item(index).data(self.core.Qt.ItemDataRole.UserRole)["id"] ==
                           request["message_id"])
            view.messages_list.scrollToItem(message)
            self.test.QTest.mouseClick(
                view.messages_list.viewport(), self.core.Qt.MouseButton.LeftButton,
                pos=view.messages_list.visualItemRect(message).center())
        else:
            raise ValueError(f"Unknown message-board action: {request['action']}")

        def state():
            return {
                "topics": [str(view.topics_list.item(index).data(self.core.Qt.ItemDataRole.UserRole))
                           for index in range(view.topics_list.count())
                           if view.topics_list.item(index).font().bold()],
                "threads": [view.threads_tree.topLevelItem(index).text(0)
                            for index in range(view.threads_tree.topLevelItemCount())
                            if view.threads_tree.topLevelItem(index).font(0).bold()],
                "messages": [view.messages_list.item(index).data(self.core.Qt.ItemDataRole.UserRole)["id"]
                             for index in range(view.messages_list.count())
                             if view.messages_list.item(index).font().bold()],
            }

        self.wait(lambda: state() == request["expected"], "expected unread fonts: " + str(request["expected"]))
        assert view.read_status_label.text() == ""
        if request.get("header"):
            try:
                self.wait(lambda: view.message_author.text() == request["header"]["from"] and
                          view.message_recipients.text() == request["header"]["to"],
                          "message From/To header " + str(request["header"]))
            except TimeoutError as error:
                selected = view._selected_message() or {}
                raise AssertionError("From={!r} To={!r} recipients={!r} users={!r}".format(
                    view.message_author.text(), view.message_recipients.text(),
                    selected.get("recipients"), view.session.users_model.contents)) from error
            assert view.message_author_row.isVisible()
            assert view.message_recipients_row.isVisible()
            layout = view.reader_panel.layout()
            assert layout.indexOf(view.message_author_row) + 1 == layout.indexOf(view.message_recipients_row)
            assert view.message_recipients_row.geometry().top() >= view.message_author_row.geometry().bottom()
        return state()

    def user_list_view(self):
        client = self.ui.client_window
        browser = client.system_browser
        client.tab_widget.setCurrentWidget(browser)
        view = browser.remote_systems_tab_group.currentWidget().user_list
        if not view.isVisible():
            button = next(button for button in browser.button_bar.findChildren(self.widgets.QPushButton)
                          if button.text() == "List All Users")
            self.click(button)
        return view

    @staticmethod
    def user_rows(view):
        from view.custom_ui_components.remote_client.views.user_list_view import ONLINE_ROLE, USER_ID_ROLE

        rows = {}
        for row in range(view.users_table.rowCount()):
            item = view.users_table.item(row, 0)
            if item is not None:
                rows[item.text()] = {"row": row, "online": bool(item.data(ONLINE_ROLE)),
                                     "id": str(item.data(USER_ID_ROLE)),
                                     "last_connection": view.users_table.item(row, 1).text(),
                                     "last_ip": view.users_table.item(row, 2).text()}
        return rows

    def force_offline(self, request):
        action = request["action"]
        if action == "connection_state":
            session = self.context.get_local_session()

            def state():
                return {
                    "connected": session.network_status_model.connected,
                    "statusbar": self.ui.statusbar.currentMessage(),
                    "system_status_visible": self.ui.system_status_panel.isVisible(),
                    "client_enabled": self.ui.centralwidget.isEnabled(),
                }

            if "connected" in request:
                # The UI notices a server-closed socket on its next send (the 1 s status refresh in live runs).
                self.wait(lambda: state()["connected"] is request["connected"],
                          f"connection state {request['connected']}")
            return state()

        if action in {"observe_user_list", "user_list_disable_push", "user_list_disable_poll"}:
            browser = self.ui.client_window.system_browser
            view = browser.remote_systems_tab_group.currentWidget().user_list
            if not view.isVisible():
                raise AssertionError("The user list must remain open while observing updates")
            if action == "user_list_disable_push":
                view._client_controller.user_status_changed.disconnect(view.refresh_if_visible)
                return {"remote": view._session_id != self.context.get_local_session().id}
            if action == "user_list_disable_poll":
                view._refresh_timer.stop()
                return True
            expected = request["expected"]
            self.wait(lambda: {name: self.user_rows(view).get(name, {}).get("online")
                               for name in expected} == expected,
                      f"user list update {expected}", timeout=request.get("timeout", 20))
            return self.user_rows(view)
        view = self.user_list_view()
        if action == "user_list":
            expected = request.get("expected")

            def online():
                return {name: row["online"] for name, row in self.user_rows(view).items()}

            if expected is not None:
                # Re-open the list so each wait sees the server's current status rather than a stale table.
                deadline = time.monotonic() + 20
                while {name: online().get(name) for name in expected} != expected:
                    if time.monotonic() >= deadline:
                        raise TimeoutError(f"user list {expected}; saw {online()}")
                    view.refresh()
                    self.wait(lambda: view.status_label.text().endswith("users")
                              or view.status_label.text().startswith("Unable"), "user list refresh")
                    if {name: online().get(name) for name in expected} != expected:
                        self.test.QTest.qWait(200)
            else:
                view.refresh()
                self.wait(lambda: view.status_label.text().endswith("users"), "user list")
            return {"users": {name: {"online": row["online"], "id": row["id"]}
                              for name, row in self.user_rows(view).items()},
                    "status": view.status_label.text(),
                    "force_enabled": view.force_offline_button.isEnabled()}

        if action not in {"force_offline", "force_offline_available", "force_offline_enabled"}:
            raise ValueError(f"Unknown force-offline command: {action}")
        usernames = request["usernames"]
        view.refresh()
        self.wait(lambda: all(self.user_rows(view).get(name, {}).get("online") for name in usernames),
                  f"{usernames} listed online")
        view.users_table.clearSelection()
        rows = self.user_rows(view)
        for name in usernames:
            index = view.users_table.model().index(rows[name]["row"], 0)
            view.users_table.scrollTo(index)
            self.test.QTest.mouseClick(
                view.users_table.viewport(), self.core.Qt.MouseButton.LeftButton, self.core.Qt.KeyboardModifier.ControlModifier,
                view.users_table.visualRect(index).center())
        assert {view.users_table.item(index.row(), 0).text()
                for index in view.users_table.selectionModel().selectedRows()} == set(usernames)
        if action == "force_offline_available":
            return view.force_offline_button.isVisible()
        if action == "force_offline_enabled":
            return view.force_offline_button.isVisible() and view.force_offline_button.isEnabled()
        self.wait(lambda: view.force_offline_button.isEnabled(), "Force Offline button")
        errors, confirmed = [], []

        def confirm():
            try:
                dialog = self.app.activeModalWidget()
                if dialog is None or dialog.windowTitle() != "Force Users Offline":
                    raise RuntimeError("Expected the Force Users Offline confirmation")
                listed = [dialog.users_list.item(index).text() for index in range(dialog.users_list.count())]
                if sorted(listed) != sorted(usernames):
                    raise RuntimeError(f"Confirmation lists {listed}, expected {usernames}")
                if request.get("ban"):
                    self.test.QTest.mouseClick(dialog.ban_checkbox, self.core.Qt.MouseButton.LeftButton,
                                               pos=self.core.QPoint(6, dialog.ban_checkbox.height() // 2))
                    if not dialog.ban_checkbox.isChecked():
                        raise RuntimeError("Ban checkbox did not toggle")
                confirmed.append(listed)
                self.click(dialog.button_box.button(self.widgets.QDialogButtonBox.StandardButton.Ok))
            except Exception:
                errors.append(traceback.format_exc())
                dialog = self.app.activeModalWidget()
                if dialog is not None:
                    dialog.reject()

        self.core.QTimer.singleShot(0, confirm)
        self.click(view.force_offline_button)
        if errors:
            raise RuntimeError(errors[0])
        assert confirmed
        self.wait(lambda: not view.status_label.text().startswith("Forcing"), "server force-offline response")
        if request.get("expect_error"):
            self.wait(lambda: view.status_label.text().startswith("Unable to force users offline"),
                      "force-offline error")
        else:
            # A successful response triggers a list reload whose status is prefixed with the result.
            self.wait(lambda: view.status_label.text().startswith("Forced")
                      and view.status_label.text().endswith("users"), "force-offline result and list reload")
        return view.status_label.text()

    def files(self, request):
        action = request["action"]
        if action == "files_api":
            from uuid import uuid4
            from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
            from utils.utilities import decode_and_parse, decode
            request_id = str(uuid4())
            responses = []
            service = self.context.get_service("files_service")
            service.add_message_listener(
                MessageMatcherBuilder(False).having("requestId", request_id).build(), responses.append)
            service.send_action(request_id, request["target_action"], request.get("payload"))
            self.wait(lambda: responses, "Files API response")
            response = json.loads(responses[0])
            payload = response.get("payload")
            return {"code": response["responseCode"], "payload":
                    decode_and_parse(payload) if response["responseCode"] == "OK" and payload else decode(payload)}

        self.ui.admin_on_click()
        tabs = self.ui.admin_window.tab_widget
        tab = next(tabs.widget(index) for index in range(tabs.count()) if tabs.tabText(index) == "Files")
        tabs.setCurrentWidget(tab)
        if action == "files_help":
            self.click(tab.help_button)
            dialog = self.app.activeModalWidget()
            if not isinstance(dialog, self.widgets.QDialog) or dialog.windowTitle() != "Admin Files Help":
                raise RuntimeError("Expected the Files help dialog")
            text = dialog.findChild(self.widgets.QTextBrowser).toPlainText()
            buttons = dialog.findChild(self.widgets.QDialogButtonBox)
            self.click(buttons.button(self.widgets.QDialogButtonBox.StandardButton.Close))
            return text
        self.wait(lambda: not tab.busy, "Files configuration load")
        if action.startswith("files_review_"):
            review = tab.upload_review
            review.refresh_button.click()
            self.wait(lambda: review.worker is None, "Files review queue")
            if action == "files_review_settings":
                review.staging_input.setText(request["staging"])
                review.chunk_input.setValue(request["chunk_size"])
                self.click(review.settings_button)
            elif action in ("files_review_publish", "files_review_delete", "files_review_download"):
                row = next(row for row, entry in enumerate(review.model.entries) if entry["id"] == request["id"])
                review.table.selectRow(row)
                if action == "files_review_publish":
                    review.directory_input.setCurrentText(request["directory"])
                    review.publish_button.click()
                elif action == "files_review_delete":
                    self.core.QTimer.singleShot(0, self.confirm_files)
                    review.delete_button.click()
                else:
                    from types import SimpleNamespace
                    from unittest.mock import patch
                    with patch("view.custom_ui_components.admin.file_upload_review.load_config",
                               lambda: SimpleNamespace(download_path=request["directory"])):
                        review.download_button.click()
                        self.wait(lambda: review.worker is None, "Download for admin review")
            elif action != "files_review_list":
                raise ValueError(action)
            self.wait(lambda: review.worker is None, "Files review operation")
            return {"entries": review.model.entries, "status": review.status.text(),
                    "staging": review.staging_input.text(), "chunk_size": review.chunk_input.value()}
        if action == "files_reload":
            tab.reload_button.click()
        elif action == "files_import":
            tab.root_input.setText(request["root"])
            tab.exclude_input.setText(request.get("exclude_regex", ""))
            if tab.entries_model.rowCount():
                self.core.QTimer.singleShot(0, self.confirm_files)
            tab.import_button.click()
        elif action == "files_save":
            for field, value in request.get("settings", {}).items():
                getattr(tab, field).setText(value)
            for edit in request.get("edits", []):
                row = next(row for row in range(tab.entries_model.rowCount())
                           if tab.entries_model.index(row, 0).data() == edit["path"])
                for column, key in ((0, "new_path"), (2, "size"), (3, "description")):
                    if key in edit:
                        tab.entries_model.setData(tab.entries_model.index(row, column), str(edit[key]))
            tab.save_button.click()
        elif action == "files_update_entry":
            row = next(row for row in range(tab.entries_model.rowCount())
                       if tab.entries_model.index(row, 0).data() == request["path"])
            tab.table.selectRow(row)
            tab.entries_model.setData(tab.entries_model.index(row, 3), request["description"])
            tab.save_entry_button.click()
        elif action == "files_new_entry":
            from view.custom_ui_components.admin.file_edit_dialog import FileEditDialog
            def accept():
                dialog = next(widget for widget in self.app.topLevelWidgets()
                              if isinstance(widget, FileEditDialog) and widget.isVisible())
                dialog.path_input.setText(request["path"])
                dialog.type_input.setCurrentText(request.get("type", "file"))
                dialog.size_input.setText(str(request.get("size", 0)))
                dialog.description_input.setPlainText(request.get("description", ""))
                dialog.validate_and_accept()
            self.core.QTimer.singleShot(0, accept)
            tab.new_entry_button.click()
        elif action == "files_delete_entry":
            row = next(row for row in range(tab.entries_model.rowCount())
                       if tab.entries_model.index(row, 0).data() == request["path"])
            tab.table.selectRow(row)
            if not tab.import_preview:
                self.core.QTimer.singleShot(0, self.confirm_files)
            tab.delete_entry_button.click()
        elif action == "files_delete_configuration":
            self.core.QTimer.singleShot(0, self.confirm_files)
            tab.delete_configuration_button.click()
        elif action == "files_compact":
            self.core.QTimer.singleShot(0, self.confirm_files)
            tab.compact_button.click()
        else:
            raise ValueError("Unknown Files test action: " + action)
        self.wait(lambda: not tab.busy and not tab.scanning, "Files operation and reload")
        return {
            "status": tab.status_label.text(),
            "configuration": tab.configuration(),
            "missing_entries": [entry["path"] for entry in tab.entries_model.entries
                                if not entry.get("exists", True)],
        }

    def confirm_files(self):
        yes = self.widgets.QMessageBox.StandardButton.Yes
        dialog = next(widget for widget in self.app.topLevelWidgets()
                      if isinstance(widget, self.widgets.QMessageBox) and widget.isVisible() and widget.button(yes))
        dialog.button(yes).click()

    def client_files(self, request):
        import threading
        from types import SimpleNamespace
        from unittest.mock import patch
        from view.custom_ui_components.remote_client.views.files_view import UploadFileDialog
        self.ui.client_on_click()
        browser = self.ui.client_window.system_browser
        remote = browser.remote_systems_tab_group.currentWidget()
        if request["action"] == "client_files_available":
            return not browser.button_bar.get_button("Files").isHidden()
        if request["action"] == "client_files_finish_transfer":
            self.file_transfer_release.set()
            view = remote.files
            self.wait(lambda: view.worker is None, "Concurrent client file transfer")
            return {"entries": view.model.entries, "status": view.status.text()}
        self.click(browser.button_bar.get_button("Files"))
        view = remote.files
        self.wait(lambda: view.worker is None, "Client file list")
        action = request["action"]
        start_only = action in ("client_files_start_upload", "client_files_start_download")
        if start_only:
            self.file_transfer_release = threading.Event()
            started = threading.Event()
            transfer_info = {}
            original_request = view.client.request

            def gated_request(target_action, payload=None):
                result = original_request(target_action, payload)
                if target_action in ("BEGIN_FILE_UPLOAD", "BEGIN_FILE_DOWNLOAD"):
                    transfer_info.update(result)
                    started.set()
                    if not self.file_transfer_release.wait(timeout=30):
                        raise TimeoutError("Live test did not release the started file transfer.")
                return result

        def start_transfer():
            if action in ("client_files_upload", "client_files_start_upload"):
                def accept(dialog):
                    dialog.show()
                    dialog.path_input.setText(request["path"])
                    dialog.description_input.setPlainText(request.get("description", ""))
                    upload = next(button for button in dialog.findChildren(self.widgets.QPushButton)
                                  if button.text() == "Upload")
                    self.wait(upload.isVisible, "Visible upload dialog button")
                    self.click(upload)
                    return dialog.result()
                with patch.object(UploadFileDialog, "exec", accept):
                    self.click(view.upload_button)
            elif action in ("client_files_download", "client_files_start_download"):
                while view.current_directory != ".":
                    view.up_button.click()
                parent = request["path"].rpartition("/")[0]
                for depth in range(1, len(parent.split("/")) + 1) if parent else ():
                    directory = "/".join(parent.split("/")[:depth])
                    if view.current_directory == directory:
                        continue
                    row = next(row for row, entry in enumerate(view.model.entries) if entry["path"] == directory)
                    index = view.model.index(row, 0)
                    view.table.scrollTo(index)
                    self.test.QTest.mouseClick(
                        view.table.viewport(), self.core.Qt.MouseButton.LeftButton, pos=view.table.visualRect(index).center())
                    self.test.QTest.mouseDClick(
                        view.table.viewport(), self.core.Qt.MouseButton.LeftButton, pos=view.table.visualRect(index).center())
                    self.wait(lambda: view.current_directory == directory, "Client directory navigation")
                row = next(row for row, entry in enumerate(view.model.entries) if entry["path"] == request["path"])
                view.table.selectRow(row)
                with patch("view.custom_ui_components.remote_client.views.files_view.load_config",
                           lambda: SimpleNamespace(download_path=request["directory"])):
                    self.click(view.download_button)
            elif action != "client_files_list":
                raise ValueError(action)

        if start_only:
            with patch.object(view.client, "request", gated_request):
                start_transfer()
                self.wait(lambda: started.is_set() or view.worker is None, "Server accepted concurrent transfer")
                if not started.is_set():
                    raise RuntimeError(view.status.text())
            assert view.worker is not None
            return {"transfer": transfer_info, "busy": True}
        start_transfer()
        self.wait(lambda: view.worker is None, "Client file transfer")
        return {"entries": view.model.entries, "status": view.status.text(),
                "upload_enabled": view.upload_button.isEnabled(),
                "download_enabled": view.download_button.isEnabled()}

    def welcome_template(self, request):
        from PyQt6.QtGui import QDesktopServices, QTextCursor
        from view.custom_ui_components.welcome.welcome_widget import WelcomeWidget

        action = request["action"]
        if action == "welcome_rendered":
            client = self.ui.client_window
            browser = client.system_browser
            client.tab_widget.setCurrentWidget(browser)
            self.click(next(button for button in browser.button_bar.findChildren(self.widgets.QPushButton)
                            if button.text() == "Welcome"))
            welcome = browser.remote_systems_tab_group.currentWidget().findChild(WelcomeWidget)
            self.wait(lambda: welcome.isVisible(), "client Welcome view")
            self.wait(lambda: request.get("contains", "") in welcome.remote_content_window.toPlainText()
                      and (not request.get("absent") or
                           request["absent"] not in welcome.remote_content_window.toPlainText()),
                      "rendered welcome content")
            page = welcome.remote_content_window
            if request.get("inline_image"):
                assert "subspace-welcome:/image-" in page.toHtml()
            if link := request.get("link"):
                from unittest.mock import patch

                cursor = page.document().find(link["label"])
                assert not cursor.isNull()
                cursor.setPosition(cursor.selectionStart())
                page.setTextCursor(cursor)
                page.ensureCursorVisible()
                point = page.cursorRect(cursor).center() + self.core.QPoint(5, 0)
                assert page.anchorAt(point) == link["url"]
                with patch.object(QDesktopServices, "openUrl", return_value=True) as open_url:
                    self.test.QTest.mouseClick(page.viewport(), self.core.Qt.MouseButton.LeftButton, pos=point)
                    open_url.assert_called_once_with(self.core.QUrl(link["url"]))
            return welcome.remote_content_window.toPlainText()

        self.ui.admin_on_click()
        tabs = self.ui.admin_window.tab_widget
        tab = next(tabs.widget(index) for index in range(tabs.count()) if tabs.tabText(index) == "System")
        tabs.setCurrentWidget(tab)
        self.click(tab.welcome_button)
        editor = tab.welcome_editor
        self.wait(lambda: editor.assets and editor.placeholder_table.rowCount(), "welcome templates and placeholders")
        selector = editor.welcome_selection_box
        if action == "welcome_template_design":
            return self.design_welcome_template(editor, request)
        if action == "welcome_template_publish":
            raw = editor.welcome_content_edit.toPlainText()
            assert raw == request["raw"]
            self.click(editor.submit_button)
            self.wait(lambda: any(asset.content == raw for asset in editor.assets), "designed HTML published")
            result = next(asset.id for asset in editor.assets if asset.content == raw)
            editor.close()
            return result
        if action == "welcome_template_create":
            selector.setCurrentIndex(0)
        else:
            index = selector.findText(request["id"])
            assert index > 0
            selector.setCurrentIndex(index)
        if action == "welcome_template_edit_existing_design":
            return self.edit_existing_welcome_layout(editor)
        if action == "welcome_template_delete":
            self.click(editor.delete_button)
            self.wait(lambda: selector.findText(request["id"]) == -1, "welcome template deletion")
            editor.close()
            return None
        if "previous" in request:
            assert editor.welcome_content_edit.toPlainText() == request["previous"]
        editor.sequence_field.setText("999")
        editor.welcome_content_edit.setPlainText(request["prefix"])
        editor.welcome_content_edit.moveCursor(QTextCursor.MoveOperation.End)
        table = editor.placeholder_table
        row = next(row for row in range(table.rowCount()) if table.item(row, 0).text() == "{{SystemName}}")
        item = table.item(row, 0)
        table.scrollToItem(item)
        position = table.visualItemRect(item).center()
        self.test.QTest.mouseClick(table.viewport(), self.core.Qt.MouseButton.LeftButton, pos=position)
        self.test.QTest.mouseDClick(table.viewport(), self.core.Qt.MouseButton.LeftButton, pos=position)
        raw = request["prefix"] + "{{SystemName}}"
        assert editor.welcome_content_edit.toPlainText() == raw, editor.welcome_content_edit.toPlainText()
        preview = request["prefix"] + table.item(row, 1).text()
        assert editor.welcome_content_preview.toPlainText() == preview
        self.click(editor.submit_button)

        def saved():
            return next((asset for asset in editor.assets if asset.content == raw), None)

        self.wait(saved, "welcome template saved by server")
        result = {"id": saved().id, "raw": raw, "preview": preview}
        editor.close()
        return result

    def design_welcome_template(self, editor, request):
        from PyQt6.QtGui import QDragEnterEvent, QDropEvent
        from view.custom_ui_components.admin.welcome_html_editor import BlockDelegate, WelcomeHtmlEditor

        assert not editor.html_button.isVisible()
        editor.welcome_content_type_selection_box.setCurrentText("HTMLContent")
        initial = "<!-- Existing content -->\n<p>Greeting: {{SystemName}}</p>"
        editor.welcome_content_edit.setPlainText(initial)
        editor.sequence_field.setText("999")
        self.click(editor.html_button)
        designer = self.widgets.QApplication.activeModalWidget()
        assert isinstance(designer, WelcomeHtmlEditor)
        designer.tabs.setCurrentIndex(1)
        designer.source.appendPlainText("<p>Discarded draft</p>")
        self.test.QTest.keyClick(designer, self.core.Qt.Key.Key_Escape)
        assert editor.welcome_content_edit.toPlainText() == initial
        self.click(editor.html_button)
        designer = self.widgets.QApplication.activeModalWidget()
        assert isinstance(designer, WelcomeHtmlEditor)
        assert designer.source.toPlainText() == initial
        names = [designer.palette.item(i).text() for i in range(designer.palette.count())]
        assert names == sorted(names, key=str.casefold)

        def drop(mime, point):
            enter = QDragEnterEvent(point, self.core.Qt.DropAction.CopyAction, mime,
                                    self.core.Qt.MouseButton.LeftButton, self.core.Qt.KeyboardModifier.NoModifier)
            self.app.sendEvent(designer.canvas.viewport(), enter)
            assert enter.isAccepted()
            event = QDropEvent(self.core.QPointF(point), self.core.Qt.DropAction.CopyAction, mime,
                               self.core.Qt.MouseButton.LeftButton, self.core.Qt.KeyboardModifier.NoModifier)
            self.app.sendEvent(designer.canvas.viewport(), event)
            assert event.isAccepted()

        def palette_drop(label, point):
            item, = designer.palette.findItems(label, self.core.Qt.MatchFlag.MatchExactly)
            drop(designer.palette.mimeData([item]), point)

        palette_drop("Heading", self.core.QPoint(16, 10))
        assert designer.canvas.topLevelItem(0).text(0) == "h2"
        self.edit_html_property(designer, "Content (HTML)", "Designed Heading")
        self.edit_html_property(designer, "color", "#123456")
        block = designer.canvas.currentItem()
        block_box = BlockDelegate.box(designer.canvas.visualItemRect(block),
                                     block.data(0, self.core.Qt.ItemDataRole.UserRole))
        grip = BlockDelegate.grip(block_box).center()
        viewport = designer.canvas.viewport()
        target = grip + self.core.QPoint(-80, 35)
        self.test.QTest.mousePress(viewport, self.core.Qt.MouseButton.LeftButton, pos=grip)
        self.test.QTest.mouseMove(viewport, target)
        self.test.QTest.mouseRelease(viewport, self.core.Qt.MouseButton.LeftButton, pos=target)
        assert "data-subspace-size" in designer.source.toPlainText()
        palette_drop("Container", self.core.QPoint(16, 220))
        container = designer.canvas.currentItem()
        assert container.text(0) == "div"
        self.toggle_html_branch(designer.canvas, container)
        paragraph = designer.canvas.visualItemRect(container.child(0))
        palette_drop("Anchor (<a>)", self.core.QPoint(paragraph.center().x(), paragraph.bottom() - 3))
        assert designer.canvas.currentItem().text(0) == "a"
        self.edit_html_property(designer, "Content (HTML)", "External example")
        self.edit_html_property(designer, "Link URL", "https://example.com/")
        self.edit_html_property(designer, "Link target", "_blank")
        self.edit_html_property(designer, "Link relationship", "noopener")
        self.toggle_html_branch(designer.canvas, designer.canvas.topLevelItem(2))
        mime = self.core.QMimeData()
        mime.setUrls([self.core.QUrl.fromLocalFile(request["image"])])
        first = designer.canvas.visualItemRect(designer.canvas.topLevelItem(0))
        drop(mime, first.topLeft() + self.core.QPoint(12, 4))
        assert designer.canvas.topLevelItem(0).text(0) == "img"
        up = next(button for button in designer.findChildren(self.widgets.QPushButton) if button.text() == "Move up")
        designer.canvas.setCurrentItem(designer.canvas.topLevelItem(1))
        self.click(up)
        assert designer.canvas.topLevelItem(0).text(0) == "h2"
        designer.tabs.setCurrentIndex(1)
        designer.source.appendPlainText("<p>Added in Source</p>")
        designer.tabs.setCurrentIndex(2)
        assert "Added in Source" in designer.preview.toPlainText()
        assert "External example" in designer.preview.toPlainText()
        raw = designer.source.toPlainText()
        assert editor.welcome_content_edit.toPlainText() == initial
        self.click(designer.apply_button)
        assert editor.welcome_content_edit.toPlainText() == raw
        return raw

    def edit_html_property(self, designer, label, value):
        table = designer.properties
        row = next(row for row in range(table.rowCount()) if table.item(row, 0).text() == label)
        item = table.item(row, 1)
        table.scrollToItem(item)
        table.setCurrentItem(item)
        table.editItem(item)
        field = next(field for field in table.findChildren(self.widgets.QLineEdit) if field.isVisible())
        field.selectAll()
        self.test.QTest.keyClicks(field, value)
        self.test.QTest.keyClick(field, self.core.Qt.Key.Key_Return)
        self.wait(lambda: value in designer.source.toPlainText(), f"HTML property {label} applied")
        self.app.processEvents()
        self.core.QCoreApplication.sendPostedEvents(None, self.core.QEvent.Type.DeferredDelete)

    def toggle_html_branch(self, canvas, item):
        canvas.scrollToItem(item)
        self.app.processEvents()
        rect = canvas.visualItemRect(item)
        point = self.core.QPoint(rect.left() - canvas.indentation() // 2, rect.center().y())
        expanded = item.isExpanded()
        self.test.QTest.mouseClick(canvas.viewport(), self.core.Qt.MouseButton.LeftButton, pos=point)
        assert item.isExpanded() != expanded, item.text(0)
        self.app.processEvents()

    def edit_existing_welcome_layout(self, editor):
        from PyQt6.QtGui import QTextDocument
        from view.custom_ui_components.admin.welcome_html_editor import WelcomeHtmlEditor

        original = editor.welcome_content_edit.toPlainText()
        self.click(editor.html_button)
        designer = self.widgets.QApplication.activeModalWidget()
        assert isinstance(designer, WelcomeHtmlEditor)
        assert designer.source.toPlainText() == original
        canvas = designer.canvas
        root = canvas.topLevelItem(0)
        assert root.text(0) == "html" and not root.isExpanded()
        self.toggle_html_branch(canvas, root)
        head, body = root.child(0), root.child(1)
        assert (head.text(0), body.text(0)) == ("head", "body")
        self.toggle_html_branch(canvas, head)
        title = head.child(0)
        assert title.text(0) == "title" and canvas.visualItemRect(title).isValid()
        self.toggle_html_branch(canvas, body)
        assert head.isExpanded() and canvas.itemAbove(body) is title
        self.toggle_html_branch(canvas, head)
        assert canvas.visualItemRect(title).isEmpty() and body.isExpanded()
        item = body
        for tag in ("table", "tbody", "tr", "td"):
            item = item.child(0)
            assert item.text(0) == tag
            self.toggle_html_branch(canvas, item)
        assert item.childCount() == 3 and item.child(0).text(0) == "h2"
        image_item = item.child(2)
        assert image_item.text(0) == "img"
        document = image_item.data(0, self.core.Qt.ItemDataRole.UserRole + 1)
        image_url = document.begin().begin().fragment().charFormat().toImageFormat().name()
        image = document.resource(QTextDocument.ResourceType.ImageResource, self.core.QUrl(image_url))
        assert image.size() == self.core.QSize(32, 16)
        canvas.setCurrentItem(item.child(0))
        self.edit_html_property(designer, "Content (HTML)", "Revised legacy heading")
        self.edit_html_property(designer, "width", "65%")
        list_item, = designer.palette.findItems("Unordered list", self.core.Qt.MatchFlag.MatchExactly)
        designer.palette.scrollToItem(list_item)
        self.app.processEvents()
        list_pos = designer.palette.visualItemRect(list_item).center()
        self.test.QTest.mouseClick(designer.palette.viewport(), self.core.Qt.MouseButton.LeftButton, pos=list_pos)
        self.test.QTest.mouseDClick(designer.palette.viewport(), self.core.Qt.MouseButton.LeftButton,
                                   pos=list_pos)
        cell = canvas.currentItem().parent()
        assert cell.isExpanded() and cell.child(3).text(0) == "ul"
        self.toggle_html_branch(canvas, cell)
        assert canvas.visualItemRect(cell.child(3)).isEmpty()
        self.toggle_html_branch(canvas, cell)
        assert canvas.visualItemRect(cell.child(3)).isValid()
        designer.tabs.setCurrentIndex(2)
        assert "Revised legacy heading" in designer.preview.toPlainText()
        raw = designer.source.toPlainText()
        assert editor.welcome_content_edit.toPlainText() == original
        self.click(designer.apply_button)
        assert editor.welcome_content_edit.toPlainText() == raw
        return raw

    def welcome_feed(self, request):
        from pathlib import Path

        from PyQt6.QtCore import QPoint
        from PyQt6.QtGui import QColor, QTextCursor, QTextFormat
        from view.custom_ui_components.welcome.feed_editor import CardColorPicker, FeedEditor, display_timestamp
        from view.custom_ui_components.welcome.welcome_widget import WelcomeWidget

        def action_buttons(browser):
            block = browser.document().begin()
            while block.isValid():
                iterator = block.begin()
                while not iterator.atEnd():
                    fragment = iterator.fragment()
                    fmt = fragment.charFormat()
                    if fmt.isAnchor() and fmt.isImageFormat():
                        yield fmt.stringProperty(QTextFormat.Property.ImageAltText), fragment.position(), fmt.anchorHref()
                    iterator += 1
                block = block.next()

        def has_button(browser, label):
            return any(text == label for text, _, _ in action_buttons(browser))

        def click_link(browser, label):
            _, start, href = next(button for button in action_buttons(browser) if button[0] == label)
            cursor = QTextCursor(browser.document())
            cursor.setPosition(start)
            browser.setTextCursor(cursor)
            browser.ensureCursorVisible()
            point = browser.cursorRect(cursor).center() + QPoint(5, 0)
            assert browser.anchorAt(point) == href, (label, point, browser.anchorAt(point), href)
            self.test.QTest.mouseClick(browser.viewport(), self.core.Qt.MouseButton.LeftButton, pos=point)

        def assert_dashboard_centered(popup):
            screen = self.window.screen().availableGeometry()
            center = self.window.geometry().center()
            width, height = popup.width(), popup.height()
            x = min(max(center.x() - (width - 1) // 2, screen.left()), screen.right() - width + 1)
            y = min(max(center.y() - (height - 1) // 2, screen.top()), screen.bottom() - height + 1)
            # Qt's offscreen window frame can nudge a screen-filling widget two pixels inward.
            assert abs(popup.geometry().x() - x) <= 2, (popup.geometry(), self.window.geometry())
            assert abs(popup.geometry().y() - y) <= 2, (popup.geometry(), self.window.geometry())

        def pick_color(editor, color, expected_presets=None, use_preset=False, cancel=False):
            before = editor.color_button.text()
            checked = []

            def choose():
                picker = dialog()
                try:
                    assert isinstance(picker, CardColorPicker)
                    assert_dashboard_centered(picker)
                    presets = {button.accessibleName(): button for button in picker.findChildren(self.widgets.QPushButton)
                               if button.accessibleName().startswith("#")}
                    if expected_presets is not None:
                        assert list(presets) == expected_presets
                    if use_preset:
                        self.click(presets[color])
                        assert picker.currentColor().name() == color
                    else:
                        picker.setCurrentColor(QColor(color))
                    buttons = picker.findChild(self.widgets.QDialogButtonBox)
                    action = self.widgets.QDialogButtonBox.StandardButton
                    self.click(buttons.button(action.Cancel if cancel else action.Ok))
                except AssertionError as error:
                    checked.append(error)
                    picker.reject()
                else:
                    checked.append(None)

            self.core.QTimer.singleShot(50, choose)
            self.click(editor.color_button)
            assert checked == [None], checked
            if cancel:
                assert editor.color_button.text() == before
            else:
                assert color in editor.color_button.text()

        def dialog():
            return self.widgets.QApplication.activeModalWidget()

        def feed_dialog(title):
            self.wait(lambda: isinstance(dialog(), FeedEditor) and dialog().windowTitle() == title, title)
            editor = dialog()
            self.wait(lambda: not editor.state.busy, "feed editor response")
            assert not editor.status.text(), editor.status.text()
            assert editor.about_action.text() == "About SubSpace Feed Editor"
            assert_dashboard_centered(editor)
            return editor

        def attach(attachments):
            if "image" not in request:
                return
            image = request["image"]
            original = self.widgets.QFileDialog.getOpenFileNames
            try:
                self.widgets.QFileDialog.getOpenFileNames = staticmethod(lambda *_: ([image], ""))
                self.click(attachments.add_button)
            finally:
                self.widgets.QFileDialog.getOpenFileNames = staticmethod(original)
            assert attachments.images.count() == 1, (Path(image).name, attachments.status.text())

        def confirm(click):
            def choose_yes():
                box = dialog()
                assert isinstance(box, self.widgets.QMessageBox)
                self.click(box.button(self.widgets.QMessageBox.StandardButton.Yes))
            self.core.QTimer.singleShot(100, choose_yes)
            click()

        action = request["action"]
        colors = [f"#{index:02x}2255" for index in range(11)]
        recent = colors[:0:-1]
        if action in ("welcome_feed_create", "welcome_feed_remove"):
            self.ui.admin_on_click()
            tabs = self.ui.admin_window.tab_widget
            tab = next(tabs.widget(i) for i in range(tabs.count()) if tabs.tabText(i) == "System")
            tabs.setCurrentWidget(tab)
            self.click(tab.welcome_button)
            welcome_edit = tab.welcome_editor
            self.wait(lambda: len(welcome_edit.assets) >= 2, "Welcome resources")
            assert_dashboard_centered(welcome_edit)
            selector = welcome_edit.welcome_content_type_selection_box
            feed_type = selector.findText("Feed")
            if action == "welcome_feed_remove":
                index = welcome_edit.welcome_selection_box.findText(request["id"])
                assert index > 0
                welcome_edit.welcome_selection_box.setCurrentIndex(index)
                confirm(lambda: self.click(welcome_edit.delete_button))
                self.wait(lambda: welcome_edit.welcome_selection_box.findText(request["id"]) == -1, "feed removed")
                welcome_edit.close()
                return
            selector.setCurrentIndex(feed_type)
            welcome_edit.sequence_field.setText("801")
            self.click(welcome_edit.submit_button)
            self.wait(lambda: welcome_edit.feed_button.isVisible() or welcome_edit.save_status.text(), "saved feed")
            assert not welcome_edit.save_status.text(), welcome_edit.save_status.text()
            feed_id = welcome_edit.selected_asset.id
            welcome_edit.welcome_selection_box.setCurrentIndex(0)
            assert not selector.model().item(feed_type).isEnabled()
            welcome_edit.welcome_selection_box.setCurrentIndex(welcome_edit.welcome_selection_box.findText(feed_id))
            self.click(welcome_edit.feed_button)
            feed = feed_dialog("Welcome Feed")
            self.click(feed.new_button)
            editor = feed_dialog("Feed Card")
            editor.title_input.setText(request["title"])
            editor.body_input.setPlainText("Card body")
            for index, color in enumerate(colors):
                pick_color(editor, color, expected_presets=colors[:index][::-1][:10])
            pick_color(editor, "#eeeeee", expected_presets=recent, cancel=True)
            pick_color(editor, recent[-1], expected_presets=recent, use_preset=True)
            pick_color(editor, "#111111", expected_presets=[recent[-1], *recent[:-1]])
            attach(editor.card_images)
            self.click(editor.save_button)
            self.wait(lambda: request["title"] in feed.content.toPlainText(), "saved card in feed")
            feed.close()
            welcome_edit.close()
            return feed_id

        self.ui.client_on_click()
        client = self.ui.client_window
        browser = client.system_browser
        client.tab_widget.setCurrentWidget(browser)
        self.click(next(button for button in browser.button_bar.findChildren(self.widgets.QPushButton)
                        if button.text() == "Welcome"))
        welcome = browser.remote_systems_tab_group.currentWidget().findChild(WelcomeWidget)
        welcome.refresh_feed()
        if action == "welcome_feed_absent":
            self.wait(lambda: "Before feed" in welcome.remote_content_window.toPlainText()
                      and "After feed" in welcome.remote_content_window.toPlainText()
                      and "Welcome Feed" not in welcome.remote_content_window.toPlainText(), "Welcome without feed")
            return welcome.remote_content_window.toPlainText()

        title = request["title"]
        page = welcome.remote_content_window
        text = page.toPlainText
        self.wait(lambda: title in text() and "Card body" in text()
                  and not welcome.feed_state.busy, "full card in Welcome")
        assert text().index("Before feed") < text().index(title) < text().index("Card body") < text().index("After feed")
        if action in ("welcome_feed_post", "welcome_feed_read", "welcome_feed_edit"):
            if has_button(page, "Hide comments"):
                click_link(page, "Hide comments")
            assert page.toHtml().count("subspace-feed-image:/") == 1
            assert "A comment with an image" not in text()

        if action == "welcome_feed_post":
            assert all(not has_button(page, label) for label in ("New card", "Edit card", "Delete card", "Add comment"))
            click_link(page, "Like")
            self.wait(lambda: has_button(page, "Remove like"), "inline like")
            click_link(page, "Dislike")
            self.wait(lambda: has_button(page, "Remove dislike"), "inline dislike")
            click_link(page, "Remove dislike")
            self.wait(lambda: has_button(page, "Dislike"), "cleared inline reaction")
            click_link(page, "Dislike")
            self.wait(lambda: has_button(page, "Remove dislike"), "restored inline reaction")
            click_link(page, "Show comments (0)")
            click_link(page, "Add comment")
            editor = feed_dialog("Feed Card")
            editor.comment_input.setPlainText("A comment with an image")
            attach(editor.comment_images)
            self.click(editor.comment_button)
            self.wait(lambda: "A comment with an image" in text(), "posted comment expanded on Welcome")
            click_link(page, "Edit comment")
            editor = feed_dialog("Feed Card")
            assert editor.comment_input.toPlainText() == "A comment with an image"
            assert editor.comment_images.images.count() == 1
            editor.comment_input.setPlainText("Edited comment with an image")
            self.click(editor.comment_button)
            self.wait(lambda: "Edited comment with an image" in text(), "edited comment")
            confirm(lambda: click_link(page, "Remove comment"))
            self.wait(lambda: "No comments yet." in text(), "author removed comment")
            click_link(page, "Add comment")
            editor = feed_dialog("Feed Card")
            editor.comment_input.setPlainText("Edited comment with an image")
            attach(editor.comment_images)
            self.click(editor.comment_button)
            self.wait(lambda: "Edited comment with an image" in text(), "replacement comment")
            for label, next_label in (
                    ("Like comment", "Remove comment like"), ("Dislike comment", "Remove comment dislike"),
                    ("Remove comment dislike", "Dislike comment"), ("Dislike comment", "Remove comment dislike")):
                click_link(page, label)
                self.wait(lambda: has_button(page, next_label), "updated comment reaction")
            assert has_button(page, "Remove dislike"), "card reaction was changed by a comment reaction"
        elif action == "welcome_feed_read":
            assert all(not has_button(page, label) for label in ("New card", "Edit card", "Delete card", "Like", "Dislike"))
            click_link(page, "Show comments (1)")
            assert "Edited comment with an image" in text()
            assert all(not has_button(page, label) for label in (
                "Add comment", "Edit comment", "Remove comment", "Like comment", "Dislike comment"))
            click_link(page, "Hide comments")
            assert "Edited comment with an image" not in text()
            assert page.toHtml().count("subspace-feed-image:/") == 1
            click_link(page, "Show comments (1)")
        elif action == "welcome_feed_edit":
            assert has_button(page, "New card") and has_button(page, "Manage feed")
            click_link(page, "Edit card")
            editor = feed_dialog("Feed Card")
            assert editor.title_input.isVisible() and editor.title_input.isEnabled()
            assert editor.title_input.text() == title
            editor.title_input.setText("Unsaved edit")
            self.click(next(button for button in editor.findChildren(self.widgets.QPushButton)
                            if button.text() == "Close"))
            self.wait(lambda: dialog() is None and not welcome.feed_state.busy, "card editor closed")
            click_link(page, "Edit card")
            editor = feed_dialog("Feed Card")
            assert editor.title_input.text() == title
            assert "#111111" in editor.color_button.text()
            for name in request["authors"]:
                assert name + " ·" in editor.content.toPlainText()
            comment_link = editor.content.document().find("Like comment")
            assert not comment_link.isNull()
            comment_link.setPosition(comment_link.selectionStart())
            editor.content.setTextCursor(comment_link)
            editor.content.ensureCursorVisible()
            point = editor.content.cursorRect(comment_link).center() + QPoint(5, 0)
            assert editor.content.anchorAt(point).startswith("subspace-feed-comment-reaction:")
            self.test.QTest.mouseClick(editor.content.viewport(), self.core.Qt.MouseButton.LeftButton, pos=point)
            self.wait(lambda: "Remove comment like" in editor.content.toPlainText(), "comment liked in card editor")
            editor.title_input.setText(request["new_title"])
            pick_color(editor, "#ffffff", expected_presets=["#111111", recent[-1], *recent[:8]])
            self.click(editor.save_button)
            title = request["new_title"]
            self.wait(lambda: title in text(), "edited card on Welcome")
            click_link(page, "Show comments (1)")
        elif action == "welcome_feed_moderate":
            if has_button(page, "Show comments (1)"):
                click_link(page, "Show comments (1)")
            assert not has_button(page, "Edit comment")
            confirm(lambda: click_link(page, "Remove comment"))
            self.wait(lambda: "No comments yet." in text(), "superadmin removed another user's comment")
            return
        elif action == "welcome_feed_delete_card":
            confirm(lambda: click_link(page, "Delete card"))
            self.wait(lambda: "No feed cards yet." in text(), "deleted inline card")
            return
        card = next(card for card in welcome.feed["cards"] if card["title"] == title)
        body = page.document().find("Card body")
        expected_foreground = "#ffffff" if card["color"] == "#111111" else "#000000"
        assert body.charFormat().foreground().color().name() == expected_foreground, page.toHtml()
        assert card["color"] in page.toHtml()
        comment_dates = [comment["createdAt"] for comment in card["comments"]]
        assert display_timestamp(card["createdAt"]) in text(), text()
        assert all(display_timestamp(date) in text() for date in comment_dates), text()
        return {"text": text(), "created_at": card["createdAt"], "comment_dates": comment_dates,
                "visible_images": page.toHtml().count("subspace-feed-image:/"), "color": card["color"],
                "card_reactions": (card["likes"], card["dislikes"], card["reaction"]),
                "comment_reactions": [(item["likes"], item["dislikes"], item["reaction"]) for item in card["comments"]]}

    def system_images(self, request):
        from PyQt6 import QtGui
        from view.custom_ui_components.welcome.welcome_widget import WelcomeWidget
        welcome = self.ui.client_window.findChild(WelcomeWidget)
        welcome_document = welcome.remote_content_window.document() if welcome is not None else None
        controller = self.context.get_controller("admin_controller")
        self.ui.admin_on_click()
        tabs = self.ui.admin_window.tab_widget
        tab = next(tabs.widget(index) for index in range(tabs.count()) if tabs.tabText(index) == "System")
        tabs.setCurrentWidget(tab)
        self.wait(lambda: tab.system_properties is not None, "System properties load")
        previous = tab.system_properties
        if request["action"] == "system_images_read":
            controller.get_system_properties()
            self.wait(lambda: tab.system_properties is not previous, "System properties refresh")
        else:
            for name, value in request.get("fields", {}).items():
                getattr(tab, name + "_edit").setPlainText(value)
            for name in request.get("images", []):
                viewer = getattr(tab, name + "_view")
                checkbox = getattr(tab, "remove_" + name + "_checkbox")
                if request["action"] in ("system_images_remove", "system_images_prepare_remove"):
                    if not checkbox.isChecked():
                        self.click(checkbox)
                elif request["action"] == "system_images_replace":
                    if checkbox.isChecked():
                        self.click(checkbox)
                    width, height = request.get("dimensions", [32, 16])
                    if request.get("noise"):
                        pixels = os.urandom(width * height * 4)
                        image = QtGui.QImage(pixels, width, height, QtGui.QImage.Format.Format_RGB32).copy()
                    else:
                        image = QtGui.QImage(width, height, QtGui.QImage.Format.Format_RGB32)
                        image.fill(QtGui.QColor(request.get("color", "green")))
                    mime = self.core.QMimeData()
                    mime.setImageData(image)
                    event = QtGui.QDropEvent(self.core.QPointF(5, 5), self.core.Qt.DropAction.CopyAction, mime,
                                            self.core.Qt.MouseButton.LeftButton, self.core.Qt.KeyboardModifier.NoModifier)
                    viewer.dropEvent(event)
                    assert event.isAccepted()
                else:
                    raise ValueError(request["action"])
            if request["action"] == "system_images_prepare_remove":
                return {"images": {
                    name: {
                        "remove_checked": getattr(tab, "remove_" + name + "_checkbox").isChecked(),
                        "preview": getattr(tab, name + "_view").image_to_base64(),
                        "enabled": getattr(tab, name + "_view").isEnabled(),
                    } for name in ("system_banner", "owner_avatar")}}
            # An earlier GET_GROUP_PROPERTIES response can replace system_properties after the save, so wait
            # for the refresh that actually holds the saved images rather than for any new object.
            image_names = request.get("images", [])
            stored_image = lambda name: getattr(tab.system_properties, "get_" + name)()[1]
            if request["action"] == "system_images_replace":
                dropped = {name: getattr(tab, name + "_view").image_to_base64() for name in image_names}
                images_saved = lambda: all(stored_image(name) == value for name, value in dropped.items())
            else:
                before_save = {name: stored_image(name) for name in image_names}
                images_saved = lambda: all(stored_image(name) != value for name, value in before_save.items())
            completed = []
            callback = lambda success, error: completed.append((success, error))
            controller.system_properties_save_completed.connect(callback)
            beats = [time.monotonic()]
            heartbeat = self.core.QTimer()
            heartbeat.timeout.connect(lambda: beats.append(time.monotonic()))
            heartbeat.start(20)
            stalled_stacks = []
            stop_watchdog = threading.Event()
            gui_thread = threading.get_ident()

            def watch_heartbeat():
                while not stop_watchdog.wait(0.1):
                    if time.monotonic() - beats[-1] > 0.5 and len(stalled_stacks) < 20:
                        frames = sys._current_frames()
                        stalled_stacks.append("".join(traceback.format_stack(frames[gui_thread])[-4:])
                                              + "\nOther threads:\n"
                                              + "\n".join("".join(traceback.format_stack(frame)[-4:])
                                                          for id_, frame in frames.items()
                                                          if id_ != gui_thread))

            watchdog = threading.Thread(target=watch_heartbeat, daemon=True)
            if request.get("noise"):
                watchdog.start()
            try:
                self.click(tab.system_info_submit_button)
                self.wait(lambda: completed or tab.save_status.text().startswith(("Save failed:", "No changes")),
                          "System image save confirmation")
                if completed and completed[0][0]:
                    self.wait(lambda: tab.system_properties is not previous and images_saved() and all(
                        getattr(tab, name + "_edit").toPlainText() == value
                        for name, value in request.get("fields", {}).items()),
                        "Saved system properties refresh")
                    if request.get("noise"):
                        assert welcome is not None
                        self.wait(lambda: welcome.remote_content_window.document() is not welcome_document
                                  and welcome.render_worker is None and welcome.pending_assets is None,
                                  "Saved image Welcome render")
            finally:
                beats.append(time.monotonic())
                heartbeat.stop()
                stop_watchdog.set()
                if request.get("noise"):
                    watchdog.join()
                controller.system_properties_save_completed.disconnect(callback)
            self.image_save_heartbeat_gap = max(
                (right - left for left, right in zip(beats, beats[1:])), default=0)
            self.image_save_stacks = stalled_stacks
        return {
            **({"heartbeat_gap": self.image_save_heartbeat_gap, "stalled_stacks": self.image_save_stacks}
               if request.get("noise") else {}),
            "status": tab.save_status.text(),
            "fields": {
                name: getattr(tab, name + "_edit").toPlainText()
                for name in ("system_name", "system_description", "system_info", "owner_name")},
            "images": {
                name: {"id": getattr(tab.system_properties, "get_" + name)()[0],
                       "value": getattr(tab.system_properties, "get_" + name)()[1],
                       "preview": getattr(tab, name + "_view").image_to_base64(),
                       "remove_checked": getattr(tab, "remove_" + name + "_checkbox").isChecked()}
                for name in ("system_banner", "owner_avatar")},
        }

    def plugins(self, request):
        runtime = self.context.plugin_runtime
        session = self.context.get_local_session()
        if request["action"] in ("plugins_install", "plugins_remove"):
            self.ui.admin_on_click()
            tabs = self.ui.admin_window.tab_widget
            tab = next(tabs.widget(index) for index in range(tabs.count())
                       if tabs.tabText(index) == "Plug-ins")
            tabs.setCurrentWidget(tab)
            installer = tab.installer
        if request["action"] == "plugins_remove":
            self.click(installer.refresh_button)
            self.wait(lambda: not installer.tasks.workers, "Installed plug-in registry")
            index = installer.selection.findData(request["key"])
            assert index != -1, installer.status.text()
            installer.selection.setCurrentIndex(index)
            prompts = {}
            timer = self.core.QTimer(installer)

            def confirm_removal():
                dialog = self.app.activeModalWidget()
                if isinstance(dialog, self.widgets.QInputDialog):
                    prompts["default"] = dialog.textValue()
                    if "scope" in request:
                        dialog.setTextValue(request["scope"])
                    dialog.accept()
                elif isinstance(dialog, self.widgets.QMessageBox):
                    prompts["confirmation"] = dialog.text()
                    dialog.button(self.widgets.QMessageBox.StandardButton.Yes).click()

            timer.timeout.connect(confirm_removal)
            timer.start(50)
            try:
                self.wait(installer.remove_button.isVisible, "Remove plug-in control")
                self.click(installer.remove_button)
                self.wait(lambda: not installer.tasks.workers, "Plug-in removal")
            finally:
                timer.stop()
                timer.deleteLater()
            return {"status": installer.status.text(), **prompts}
        if request["action"] == "plugins_install":
            choose = self.widgets.QFileDialog.getOpenFileName
            confirm = self.widgets.QMessageBox.warning
            prompts = []
            timer = None
            if request.get("confirm_replacement"):
                timer = self.core.QTimer(installer)

                def accept_prompt():
                    dialog = self.app.activeModalWidget()
                    if isinstance(dialog, self.widgets.QMessageBox) and dialog.button(self.widgets.QMessageBox.StandardButton.Yes):
                        prompts.append(dialog.text())
                        dialog.button(self.widgets.QMessageBox.StandardButton.Yes).click()

                timer.timeout.connect(accept_prompt)
                timer.start(50)
            try:
                self.widgets.QFileDialog.getOpenFileName = lambda *args: (request["path"], "")
                if not request.get("confirm_replacement"):
                    self.widgets.QMessageBox.warning = lambda *args: self.widgets.QMessageBox.StandardButton.Yes
                self.click(installer.install_button)
                self.wait(lambda: not installer.tasks.workers, "Plugin bundle installation")
            finally:
                if timer is not None:
                    timer.stop()
                    timer.deleteLater()
                self.widgets.QFileDialog.getOpenFileName = choose
                self.widgets.QMessageBox.warning = confirm
            assert installer.status.text().startswith("Installed"), installer.status.text()
            return {"status": installer.status.text(), "prompts": prompts}
        if request["action"] == "plugins_request":
            from plugins.runtime import PluginTasks
            from controller.services.file_transfer_client import FileTransferClient
            tasks = PluginTasks()
            results, failures = [], []
            client = (FileTransferClient(session.network, component=request["component"],
                                         actions=(request["method"],))
                      if request.get("component") else runtime.client(session.network))
            tasks.submit(lambda: client.request(
                request["method"], request.get("payload")), results.append, failures.append)
            self.wait(lambda: not tasks.workers, "Plugin API response")
            return {"result": results[0] if results else None, "error": failures[0] if failures else ""}
        if request["action"] == "plugins_seed_client_module":
            from plugins.runtime import PluginTasks
            tasks = PluginTasks()
            results, failures = [], []
            tasks.submit(lambda: runtime.install_client(request["path"]), results.append, failures.append)
            self.wait(lambda: not tasks.workers, "Local client plugin installation")
            assert not failures, failures
            return results[0]
        browser = self.ui.client_window.system_browser
        remote = browser.remote_systems_tab_group.currentWidget()
        remote.select_content("Plug-ins")
        view = remote.plugins
        self.wait(lambda: not view.tasks.workers, "Server plugin descriptors")
        if request["action"] == "plugins_client_manage":
            operation = request.get("operation")
            if operation is None:
                return {"install": view.install_button.isVisible(), "uninstall": view.uninstall_button.isVisible()}
            choose_bundle = self.widgets.QFileDialog.getOpenFileName
            choose_module = self.widgets.QInputDialog.getItem
            confirm = self.widgets.QMessageBox.warning
            try:
                self.widgets.QFileDialog.getOpenFileName = lambda *args: (request["path"], "")
                self.widgets.QInputDialog.getItem = lambda *args, **kwargs: (request["key"], True)
                self.widgets.QMessageBox.warning = lambda *args: self.widgets.QMessageBox.StandardButton.Yes
                button = view.install_button if operation == "install" else view.uninstall_button
                self.wait(button.isVisible, f"Client module {operation} control")
                self.click(button)
                self.wait(lambda: not view.tasks.workers, f"Client module {operation}")
            finally:
                self.widgets.QFileDialog.getOpenFileName = choose_bundle
                self.widgets.QInputDialog.getItem = choose_module
                self.widgets.QMessageBox.warning = confirm
            return {"status": view.status.text()}
        if request["action"] == "plugins_list":
            if request.get("select_first") and view.descriptors:
                view.selection.setCurrentIndex(1)
            return {"descriptors": view.descriptors, "status": view.status.text(),
                    "selection_index": view.selection.currentIndex()}
        if request["action"] == "plugins_graffiti":
            self.window.resize(1600, 1000)
            index = next((index for index in range(view.selection.count())
                          if view.selection.itemData(index)
                          and view.selection.itemData(index)["key"] == "subspace.system-graffiti"), None)
            assert index is not None, view.status.text()
            view.selection.setCurrentIndex(index)
            self.wait(lambda: view.stack.currentWidget() is not view.placeholder, "Contained graffiti wall")
            widget = view.stack.currentWidget()
            self.wait(lambda: widget.loaded and not widget.busy, "Graffiti list")
            operation = request.get("operation", "list")
            if operation == "add":
                self.click(widget.add_button)
                editor = widget.editor
                self.wait(editor.isVisible, "Add site edit screen")
                for key, field in editor.fields.items():
                    field.setText(request["entry"][key])
                editor.port.setValue(request["entry"]["port"])
                self.click(editor.save_button)
                self.wait(lambda: not widget.busy, "Graffiti save")
                assert not editor.isVisible(), editor.error.text()
            elif operation == "search":
                widget.search_input.setText(request["query"])
                self.click(widget.search_button)
                self.wait(lambda: not widget.busy, "Graffiti search")
            else:
                self.click(widget.list_button)
                self.wait(lambda: not widget.busy, "Graffiti list all")
            widget.redraw()
            widget.terminal.grab().save(str(self.directory / "system-graffiti.png"))
            return {"entries": widget.entries, "text": widget.terminal.toPlainText(),
                    "contained": widget.parent() is view.stack,
                    "ansi": widget.CAPABILITIES == frozenset({"ansi-terminal"}),
                    "colors": sorted({cell.style.foreground for row in widget.terminal.screen for cell in row})}
        if request["action"] == "plugins_echo":
            index = next((index for index in range(view.selection.count())
                          if view.selection.itemData(index)
                          and view.selection.itemData(index)["key"] == "example.echo"), None)
            assert index is not None, view.status.text()
            view.selection.setCurrentIndex(index)
            self.wait(lambda: view.stack.currentWidget() is not view.placeholder, "Contained plugin widget")
            widget = view.stack.currentWidget()
            widget.input.setText(request["text"])
            self.click(widget.send)
            self.wait(lambda: widget.send.isEnabled(), "Mediator plugin response")
            return {"text": widget.output.text(), "contained": widget.parent() is view.stack}
        raise ValueError(request["action"])

    def responsive_buttons(self):
        from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout

        original_size = self.window.size()
        snapshots = []
        browser = self.ui.client_window.system_browser
        self.ui.client_window.tab_widget.setCurrentWidget(browser)
        self.click_sidebar("Files")
        # The tab bar is hidden behind the sidebar; show it so its flow layout is exercised too.
        browser.button_bar.show()
        try:
            for width in (260, 1200, 260):
                browser.button_bar.setFixedWidth(width)
                self.test.QTest.qWait(250)
                groups = []
                for layout in self.window.findChildren(ButtonFlowLayout):
                    parent = layout.parentWidget()
                    if parent is None or not parent.isVisible():
                        continue
                    buttons = [layout.itemAt(index).widget() for index in range(layout.count())]
                    buttons = [button for button in buttons
                               if isinstance(button, self.widgets.QPushButton) and button.isVisible()]
                    if not buttons:
                        continue
                    wrapped = len({button.y() for button in buttons}) > 1
                    widest = max(button.sizeHint().width() for button in buttons)
                    for button in buttons:
                        expected_width = widest if wrapped else button.sizeHint().width()
                        assert button.width() == expected_width, (button.text(), button.size(), button.sizeHint())
                        assert button.height() == button.sizeHint().height()
                        assert parent.rect().contains(button.geometry()), (button.text(), button.geometry())
                    for previous, button in zip(buttons, buttons[1:]):
                        if button.y() == previous.y():
                            assert button.x() == previous.x() + previous.width() + layout.spacing()
                        else:
                            assert button.y() > previous.y()
                    groups.append({"labels": [button.text() for button in buttons],
                                   "rows": len({button.y() for button in buttons})})
                assert groups
                snapshots.append(groups)
        finally:
            browser.button_bar.setMinimumWidth(0)
            browser.button_bar.setMaximumWidth(16777215)
            browser.button_bar.hide()
            self.window.resize(original_size)
        return snapshots

    def admin_user_save(self, request):
        from view.custom_ui_components.admin.user_edit_dialog import UserEditDialog

        self.ui.admin_on_click()
        tabs = self.ui.admin_window.tab_widget
        tab = next(tabs.widget(index) for index in range(tabs.count())
                   if tabs.tabText(index) == "Users")
        tabs.setCurrentWidget(tab)
        self.wait(lambda: tab.users and tab.roles, "admin users and roles")
        editing = "user_id" in request
        if editing:
            index = next(index for index, user in enumerate(tab.users)
                         if user.id == request["user_id"])
            tab.user_selection_box.setCurrentIndex(index)

        def configure_user():
            dialog = self.widgets.QApplication.activeModalWidget()
            assert isinstance(dialog, UserEditDialog)
            dialog.first_name_input.setText(request["first_name"])
            dialog.last_name_input.setText(request["last_name"])
            if not editing:
                dialog.password_input.setText(request["password"])
                roles = dialog.unassigned_roles_list
                index = next(index for index in range(roles.count())
                             if roles.item(index).text().endswith(": NormalUsersRole"))
                roles.setCurrentRow(index)
                self.click(dialog.assign_role_button)
            buttons = dialog.findChild(self.widgets.QDialogButtonBox)
            self.click(buttons.button(self.widgets.QDialogButtonBox.StandardButton.Save))

        self.core.QTimer.singleShot(100, configure_user)
        self.click(tab.submit_button if editing else tab.new_user_button)
        self.wait(lambda: any(
            user.firstName == request["first_name"] and user.lastName == request["last_name"]
            for user in tab.users), "server-confirmed user save and list refresh")
        user = next(user for user in tab.users
                    if user.firstName == request["first_name"] and user.lastName == request["last_name"])
        return {"id": user.id, "roles": user.assignedRoleIds}

    def admin_users_load(self, request):
        self.ui.admin_on_click()
        tabs = self.ui.admin_window.tab_widget
        tab = next(tabs.widget(index) for index in range(tabs.count())
                   if tabs.tabText(index) == "Users")
        tabs.setCurrentWidget(tab)
        self.wait(lambda: tab.users and tab.roles, "admin users and roles")
        if request["action"] == "admin_user_delete":
            user_id = request["user_id"]
            tab.user_selection_box.setCurrentIndex(next(
                index for index, user in enumerate(tab.users) if user.id == user_id))
            self.click(tab.delete_user_button)
            self.wait(lambda: all(user.id != user_id for user in tab.users), "deleted user removed from UI")
            return int(tab.total_users_value_label.text())
        # The tab loads users once when the admin window is built, which may precede other clients' logons.
        changed = self.context.get_controller("admin_controller").users_model.user_model_changed
        reloaded = []
        callback = lambda: reloaded.append(True)
        changed.connect(callback)
        try:
            tab.get_users()
            self.wait(lambda: bool(reloaded), "reloaded admin users")
        finally:
            changed.disconnect(callback)
        user = next(user for user in tab.users if user.id == request["user_id"])
        return {"last_connection": user.lastLogIn, "last_ip": user.ipAddress}

    def role_authorization(self, request):
        self.ui.admin_on_click()
        tabs = self.ui.admin_window.tab_widget
        tab = self.ui.admin_window.findChild(self.widgets.QWidget, "role_authorization_tab")
        tabs.setCurrentWidget(tab)
        self.wait(lambda: tab.table_widget.isEnabled(), "Role Authorization mappings")
        component, action = request["mapping"]
        table = tab.table_widget

        def find_row():
            return next((row for row in range(table.rowCount())
                         if [table.item(row, column).text() for column in (0, 1)] == [component, action]), None)

        def enter_cell(row, column, text, already_editing=False):
            if not already_editing:
                item = table.item(row, column)
                table.setCurrentItem(item)
                table.editItem(item)
            editor = next(editor for editor in table.findChildren(self.widgets.QLineEdit) if editor.isVisible())
            editor.selectAll()
            self.test.QTest.keyClicks(editor, text)
            self.test.QTest.keyClick(editor, self.core.Qt.Key.Key_Return)
            self.wait(lambda: table.item(row, column).text() == text, f"committed cell {column}: {text}")

        row = find_row()
        operation = request["operation"]
        if operation == "create":
            assert row is None
            self.click(tab.add_button)
            row = table.currentRow()
            enter_cell(row, 0, component, already_editing=True)
            enter_cell(row, 1, action)
        else:
            assert row is not None
        if operation == "delete":
            table.selectRow(row)
            self.click(tab.delete_button)
        else:
            enter_cell(row, 2, request["field"])
        self.click(tab.save_button)
        self.wait(lambda: tab.save_button.isEnabled(), "Role Authorization save response")
        assert tab.status_label.text() == "Changes saved.", tab.status_label.text()
        row = find_row()
        return None if row is None else tab.row_mapping(row)

    def admin_property_group(self, request):
        from view.custom_ui_components.admin.role_edit_dialog import RoleEditDialog

        group, operation, name = request["group"], request["operation"], request["name"]
        self.ui.admin_on_click()
        tabs = self.ui.admin_window.tab_widget
        title = {"properties": "Properties", "plugins": "Plug-ins", "roles": "User Roles"}[group]
        tab = next(tabs.widget(index) for index in range(tabs.count()) if tabs.tabText(index) == title)
        tabs.setCurrentWidget(tab)

        if group == "roles":
            def role_named():
                return next((role for role in (tab.roles or {}).values() if role.name == name), None)

            self.wait(lambda: tab.roles, "User Roles load")
            if operation == "delete":
                index = next(index for index in range(tab.role_selection_box.count())
                             if tab.role_selection_box.itemText(index).endswith(": " + name))
                tab.role_selection_box.setCurrentIndex(index)
                self.click(tab.delete_role_button)
                self.wait(lambda: role_named() is None, "server-confirmed role delete")
                return {}

            def configure_role():
                dialog = self.widgets.QApplication.activeModalWidget()
                assert isinstance(dialog, RoleEditDialog)
                dialog.name_input.setText(name)
                dialog.view_users_checkbox.setChecked(operation == "edit")
                save = dialog.findChild(self.widgets.QDialogButtonBox).button(self.widgets.QDialogButtonBox.StandardButton.Save)
                self.click(save)

            if operation == "edit":
                index = next(index for index in range(tab.role_selection_box.count())
                             if tab.role_selection_box.itemText(index).endswith(": " + request["original"]))
                tab.role_selection_box.setCurrentIndex(index)
            self.core.QTimer.singleShot(100, configure_role)
            self.click(tab.submit_role_button if operation == "edit" else tab.new_role_button)
            self.wait(lambda: role_named() is not None and role_named().viewUsers == (operation == "edit"),
                      "server-confirmed role save")
            return {"id": role_named().id}

        table = tab.table_widget if group == "properties" else tab.plugins_table_widget
        value_column = 2 if group == "properties" else 4

        def row_named(row_name):
            return next((row for row in range(table.rowCount())
                         if table.item(row, 1) and table.item(row, 1).text() == row_name), None)

        def row_value(row_name):
            row = row_named(row_name)
            return None if row is None else table.item(row, value_column).text()

        self.wait(lambda: tab.is_accepting_user_input, f"{title} load")
        if group == "plugins":
            buttons = tab.findChildren(self.widgets.QPushButton)
            assert all(button.text() not in ("Add", "Delete") for button in buttons)
            labels = {button.text() for button in buttons if button.isVisible()}
            assert {"Install Server + Client", "Install Client Only"} <= labels
        if operation == "create":
            assert group == "properties"
            dialog = tab.add_property_dialog
            self.click(tab.add_button)
            dialog.name_input.setText(name)
            dialog.value_input.setText(request["value"])
            self.click(dialog.ok_button)
        elif operation == "edit":
            table.item(row_named(name), value_column).setText(request["value"])
        else:
            table.setCurrentCell(row_named(name), value_column)
            assert group == "properties"
            delete_button = tab.delete_button
            self.wait(delete_button.isVisible, f"{title} Delete button visibility")
            self.click(delete_button)
            self.wait(lambda: row_named(name) is None, f"server-confirmed {group} delete")
            return {}
        self.wait(lambda: row_value(name) == request["value"] and tab.is_accepting_user_input,
                  f"server-confirmed {group} save")
        return {"id": table.item(row_named(name), 0).text()}

    def role_permissions(self, request):
        from PyQt6.QtWidgets import QDialogButtonBox
        from view.custom_ui_components.admin.role_edit_dialog import RoleEditDialog, RolePermissionGroup

        self.ui.admin_on_click()
        tabs = self.ui.admin_window.tab_widget
        tab = next(tabs.widget(index) for index in range(tabs.count())
                   if tabs.tabText(index) == "User Roles")
        tabs.setCurrentWidget(tab)
        self.wait(lambda: tab.roles, "User Roles load")
        permission_groups = tab.findChildren(RolePermissionGroup)
        assert all(group.heading.font().bold() for group in permission_groups)
        groups = {group.heading.text() for group in permission_groups}
        expected_groups = {"Administration", "Properties", "Feeds", "Messages", "Users", "Chat Rooms", "Files"}
        assert expected_groups <= groups, groups

        seeded_permissions = {}
        for role_name in ("NormalUsersRole", "TrialUsersRole"):
            index = next(index for index in range(tab.role_selection_box.count())
                         if tab.role_selection_box.itemText(index).endswith(": " + role_name))
            tab.role_selection_box.setCurrentIndex(index)
            seeded_permissions[role_name] = {
                "viewUsers": tab.view_users_checkbox.isChecked(),
                "chatRooms": tab.chat_rooms_checkbox.isChecked(),
                "sixDegrees": tab.six_degrees_checkbox.isChecked(),
                "limitConnTime": tab.limit_connection_time_checkbox.isChecked(),
                "limitDailyConns": tab.limit_daily_connections_checkbox.isChecked(),
                "minutesLimit": tab.minutes_per_connection_text.toPlainText(),
                "maxDailyConns": tab.daily_connections_text.toPlainText(),
            }

        def configure_role():
            dialog = self.widgets.QApplication.activeModalWidget()
            assert isinstance(dialog, RoleEditDialog)
            dialog_groups = dialog.findChildren(RolePermissionGroup)
            assert {group.heading.text() for group in dialog_groups} == expected_groups
            assert all(group.heading.font().bold() for group in dialog_groups)
            for group in dialog_groups:
                for checkbox in group.findChildren(self.widgets.QCheckBox):
                    assert group.rect().contains(checkbox.geometry())
                    assert checkbox.width() >= checkbox.sizeHint().width()
                    assert checkbox.height() >= checkbox.sizeHint().height()
            dialog.name_input.setText(request["name"])
            for checkbox in ("view_users_checkbox", "chat_rooms_checkbox", "six_degrees_checkbox", "post_to_feed_checkbox"):
                getattr(dialog, checkbox).setChecked(True)
            save_button = dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Save)
            self.click(save_button)

        self.core.QTimer.singleShot(100, configure_role)
        self.click(tab.new_role_button)
        self.wait(lambda: any(role.name == request["name"] for role in tab.roles.values()),
                  "new role saved by server")
        role = next(role for role in tab.roles.values() if role.name == request["name"])
        role_index = next(index for index in range(tab.role_selection_box.count())
                          if tab.role_selection_box.itemText(index).endswith(": " + role.name))
        tab.role_selection_box.setCurrentIndex(role_index)
        actual = {
            "viewUsers": tab.view_users_checkbox.isChecked(),
            "chatRooms": tab.chat_rooms_checkbox.isChecked(),
            "sixDegrees": tab.six_degrees_checkbox.isChecked(),
            "postToFeed": tab.post_to_feed_checkbox.isChecked(),
        }
        assert all(actual.values()), actual
        authorization_tab = next(tabs.widget(index) for index in range(tabs.count())
                                 if tabs.tabText(index) == "Role Authorization")
        tabs.setCurrentWidget(authorization_tab)
        table = authorization_tab.table_widget
        self.wait(lambda: table.rowCount() > 0 and table.isEnabled(), "seeded authorization mappings")
        mappings = [
            [table.item(row, column).text() for column in range(3)]
            for row in range(table.rowCount())
        ]
        return {"role_id": role.id, "permissions": actual, "groups": sorted(expected_groups),
                "seeded_permissions": seeded_permissions, "mappings": mappings}

    def guest_access_request(self, request):
        client = self.ui.client_window
        self.ui.client_on_click()
        entries = client.systems_list

        def guest_entry():
            return next((entries.item(index) for index in range(entries.count())
                         if entries.item(index).text().endswith(": " + request["name"])), None)

        self.click(client.add_system_button)
        dialog = client.add_system_dialog
        self.wait(dialog.isVisible, "Add System dialog")
        dialog.name_input.setText(request["name"])
        dialog.ip_input.setText(request["address"])
        self.click(dialog.ok_button)
        self.wait(lambda: guest_entry() is not None, "guest address-book entry")
        entries.setCurrentItem(guest_entry())
        browser = client.system_browser
        tabs = browser.remote_systems_tab_group
        opened = tabs.count()
        self.click(client.connect_button)
        self.wait(lambda: tabs.count() == opened + 1, "guest remote tab")
        tabs.setCurrentIndex(opened)
        guest = tabs.currentWidget()
        self.wait(lambda: not browser.button_bar.get_button("Request Access").isHidden(),
                  "guest Request Access button")
        request_item = client.navigation_list.findItems("Request Access", self.core.Qt.MatchFlag.MatchExactly)[0]
        self.wait(lambda: not request_item.isHidden(), "guest Request Access sidebar item")
        navigation = {label: not button.isHidden() for label, button in browser.button_bar.buttons.items()}
        self.click(browser.button_bar.get_button("Request Access"))
        form = guest.access_request
        self.wait(lambda: form.form_fields, "guest access request form")
        for field, value in zip(form.form_fields, request["form"]):
            if isinstance(field, self.widgets.QLineEdit):
                field.setText(value)
            else:
                field.setPlainText(value)
        self.click(form.submit_button)
        if request.get("expect_error"):
            self.wait(lambda: form.error_label.text(), "guest access request error")
            assert form.isVisible() and not browser.button_bar.get_button("Request Access").isHidden()
            return form.error_label.text()
        self.wait(lambda: guest.welcome.session.registration_form_model.is_accepted is True,
                  "server-accepted guest access request")
        access_button = browser.button_bar.get_button("Request Access")
        self.wait(access_button.isHidden, "submitted request hidden")
        self.wait(request_item.isHidden, "submitted request hidden from the sidebar")
        assert guest.button_bar_selected_name == "Welcome"
        assert guest.welcome.isVisible() and not form.isVisible()
        tabs.setCurrentIndex(0)
        tabs.setCurrentWidget(guest)
        assert access_button.isHidden()
        self.click(browser.button_bar.get_button("Disconnect"))
        self.wait(lambda: tabs.count() == opened, "guest disconnected")
        entries.setCurrentItem(guest_entry())

        def guest_connect_ready():
            # The systems list can be rebuilt by a model refresh, dropping the selection; keep reselecting it.
            if entries.currentItem() is not guest_entry():
                entries.setCurrentItem(guest_entry())
            return client.connect_button.isVisible() and client.connect_button.isEnabled()

        self.wait(guest_connect_ready, "guest Connect restored")
        self.click(client.connect_button)
        self.wait(lambda: tabs.count() == opened + 1, "guest reconnected")
        tabs.setCurrentIndex(opened)
        self.wait(lambda: not access_button.isHidden() and access_button.isEnabled(),
                  "request access restored after reconnect")
        return {"navigation": navigation, "accepted": True, "restored": True}

    def accepted_user_role(self, request):
        self.ui.admin_on_click()
        tab = self.ui.admin_window.user_roles_tab
        self.wait(lambda: tab.roles_loaded and tab.accepted_role_settings_loaded, "accepted user role settings")
        if request.get("role") is None:
            return {"selected": tab.accepted_role_box.currentData(),
                    "prompted": tab.prompt_shown,
                    "roles": [tab.accepted_role_box.itemText(i) for i in range(tab.accepted_role_box.count())]}
        self.ui.admin_window.tab_widget.setCurrentWidget(tab)
        index = tab.accepted_role_box.findText(request["role"])
        assert index > 0
        tab.accepted_role_box.setCurrentIndex(index)
        role_id = tab.accepted_role_box.currentData()
        self.click(tab.accepted_role_save)
        self.wait(lambda: tab.accepted_role_property is not None
                  and tab.accepted_role_property["value"] == role_id, "accepted user role saved")
        return {"role_id": role_id}

    def review_registration(self, approve):
        self.ui.notif_on_click()
        dashboard = self.ui.notif_window

        def find_request():
            return next((dashboard.notif_list.item(i) for i in range(dashboard.notif_list.count())
                         if "Request for Access" in dashboard.notif_list.item(i).text()), None)

        self.wait(lambda: find_request() is not None, "registration notification")
        notification = find_request()
        notification_id = notification.id
        dashboard.notif_list.setCurrentItem(notification)
        button = dashboard.approve_button if approve else dashboard.reject_button
        self.wait(button.isVisible, "registration decision button")
        dashboard.access_review_status.clear()
        self.click(button)
        self.wait(lambda: dashboard.access_review_status.text().startswith(
            ("Access decision failed:", "Access decision submitted.")), "registration decision response")
        return {"status": dashboard.access_review_status.text(), "notification_id": notification_id}

    def help_about(self, window, title):
        """Opens Help > About from the window's menu bar and checks the license attribution before closing it."""
        menu = window.findChild(self.widgets.QMenu, "help_menu")
        action = next(action for action in menu.actions() if action.objectName() == "about_action")
        assert action.text() == title

        def open_dialogs():
            return [dialog for dialog in window.findChildren(self.widgets.QMessageBox, "about_dialog")
                    if dialog.isVisible()]

        action.trigger()
        self.wait(open_dialogs, title)
        dialog = open_dialogs()[0]
        assert "Original author: Michael C Snavely, Sr." in dialog.text(), dialog.text()
        assert "GPL-3.0-only" in dialog.text() and "SubSpace" in dialog.text()
        self.click(dialog.button(self.widgets.QMessageBox.StandardButton.Ok))
        self.wait(lambda: not open_dialogs(), f"{title} closed")

    def avatar(self, request):
        from PyQt6.QtGui import QColor, QImage

        operation = request["operation"]
        client = self.ui.client_window
        client.tab_widget.setCurrentWidget(client.system_browser)
        system = client.profile_systems()[0]
        controller = self.context.get_controller("client_controller")
        if operation == "read":
            expected = request["expected"]
            owner = request["user_id"]

            def loaded():
                controller.request_user_avatars(system.session_id, [owner])
                self.test.QTest.qWait(300)
                return (controller.avatars_model.get(system.session_id, owner) is not None) == expected

            self.wait(loaded, f"avatar present={expected}")
            encoded = controller.avatars_model.get(system.session_id, owner)
            return {"avatar": encoded}
        self.ui.show_settings_window()
        settings = self.ui.settings_window
        settings.show_page("Profile")
        settings.reload_profile_systems()
        self.wait(settings.choose_avatar_button.isEnabled, "avatar controls")
        if operation == "set":
            path = self.directory / "avatar.png"
            image = QImage(64, 64, QImage.Format.Format_RGB32)
            image.fill(QColor(request["color"]))
            assert image.save(str(path))
            dialog = self.widgets.QFileDialog
            original = dialog.getOpenFileName
            dialog.getOpenFileName = staticmethod(lambda *args, **kwargs: (str(path), ""))
            try:
                self.click(settings.choose_avatar_button)
            finally:
                dialog.getOpenFileName = original
        else:
            self.click(settings.remove_avatar_button)
        self.wait(lambda: settings.profile_status.text() == "Avatar saved.", "avatar saved")
        return settings.profile_status.text()

    def unified_window(self):
        assert self.ui.client_window is not None and self.ui.client_window.isVisible()
        assert self.ui.admin_host is not None
        self.ui.status_action.trigger()
        self.wait(self.ui.status_window.isVisible, "status popover")
        assert self.ui.application_log.isVisible()
        self.click(self.ui.log_toggle_button)
        assert self.ui.application_log.isHidden()
        self.click(self.ui.log_toggle_button)
        assert self.ui.application_log.isVisible()
        self.ui.status_window.hide()
        self.help_about(self.window, "About SubSpace")

    def minimize_to_ribbon(self):
        self.window.showMinimized()
        self.wait(lambda: self.ui.ribbon.isVisible(), "status ribbon")
        ribbon = self.ui.ribbon
        self.wait(lambda: ribbon.metric_labels["connectedUsers"][1].text() != "", "ribbon stats")
        stats = {key: ribbon.metric_labels[key][1].text()
                 for key in ("connectedUsers", "loggedInUsers", "totalMessages")}
        self.click(ribbon.restore_button)
        self.wait(lambda: not ribbon.isVisible() and not self.window.isMinimized(), "window restored")
        return stats

    def network_messages(self):
        import base64
        from unittest.mock import patch

        self.ui.skip_network_timer = True
        self.click(self.ui.refresh_notifications_button)
        self.click(self.ui.messages_button)
        viewer = self.ui.message_viewer
        refresh = next(button for button in viewer.findChildren(self.widgets.QPushButton)
                       if button.text() == "Refresh")

        def traffic():
            return [viewer.message_list.item(i) for i in range(viewer.message_list.count())]

        action = "GET_NOTIFICATIONS_FOR_USER"
        self.test.QTest.keyClicks(viewer.search_text, action)
        self.test.QTest.keyClick(viewer.search_text, self.core.Qt.Key.Key_Return)

        def action_messages(incoming):
            return [item for item in traffic() if item.is_incoming == incoming
                    and item.wrapped_message.parsed_message
                    and item.wrapped_message.parsed_message.get("targetAction") == action]

        def notification_pair():
            self.click(refresh)
            requested = {item.wrapped_message.parsed_message["requestId"] for item in action_messages(False)}
            return {item.wrapped_message.parsed_message["requestId"] for item in action_messages(True)} & requested

        self.wait(notification_pair, "captured notification request and response")
        requested = {item.wrapped_message.parsed_message["requestId"] for item in action_messages(False)}
        assert len(action_messages(True)) + len(action_messages(False)) == len(traffic())
        viewer.incoming_checkbox.click()
        assert traffic() and all(item.is_incoming for item in traffic())
        response = next(item for item in action_messages(True)
                        if item.wrapped_message.parsed_message["requestId"] in requested)
        response_id = response.id
        viewer.message_list.setCurrentItem(response)
        raw = viewer.tab_widget.widget(viewer.RAW_TAB).text_area.toPlainText()
        parsed = json.loads(raw)
        assert parsed["targetAction"] == action and parsed["responseCode"] == "OK"

        tab_bar = viewer.tab_widget.tabBar()
        self.test.QTest.mouseClick(
            tab_bar, self.core.Qt.MouseButton.LeftButton, pos=tab_bar.tabRect(viewer.FIELDS_TAB).center())
        assert viewer.tab_widget.currentIndex() == viewer.FIELDS_TAB
        fields = viewer.tab_widget.currentWidget()

        def select_payload():
            row = next(i for i in range(fields.fields_table.rowCount())
                       if fields.fields_table.item(i, 0).text() == "payload")
            fields.fields_table.setCurrentCell(row, 1)
            return fields.field_value.toPlainText()

        assert select_payload() == base64.b64decode(parsed["payload"]).decode("utf-8")
        viewer.decode_checkbox.click()
        assert select_payload() == parsed["payload"]
        destination = self.directory / "network-response.json"
        with patch.object(self.widgets.QFileDialog, "getSaveFileName", return_value=(str(destination), "")):
            self.click(viewer.export_button)
        assert json.loads(destination.read_text(encoding="utf-8")) == parsed

        self.test.QTest.mouseClick(
            tab_bar, self.core.Qt.MouseButton.LeftButton, pos=tab_bar.tabRect(viewer.RAW_TAB).center())
        assert viewer.tab_widget.currentIndex() == viewer.RAW_TAB
        assert viewer.tab_widget.currentWidget().text_area.toPlainText() == raw

        viewer.outgoing_checkbox.click()
        assert traffic() and all(item.is_outgoing for item in traffic())
        viewer.search_text.selectAll()
        self.test.QTest.keyClick(viewer.search_text, self.core.Qt.Key.Key_Backspace)
        self.test.QTest.keyClick(viewer.search_text, self.core.Qt.Key.Key_Return)
        viewer.match_req_resp_checkbox.click()
        grouped = traffic()
        index = next(i for i, item in enumerate(grouped) if item.id == response_id)
        matching_request = grouped[index + 1]
        assert matching_request.is_outgoing
        assert matching_request.wrapped_message.parsed_message["requestId"] == parsed["requestId"]
        self.help_about(viewer, "About SubSpace Network Messages")
        viewer.close()

    def remote_connection_setup(self, request):
        client = self.ui.client_window
        self.ui.client_on_click()
        self.click(client.add_system_button)
        dialog = client.add_system_dialog
        self.wait(dialog.isVisible, "Add System dialog")
        dialog.name_input.setText(request["name"])
        dialog.ip_input.setText(request["address"])
        dialog.user_id_input.setText(request["user_id"])
        dialog.user_name_input.setText(request["user_name"])
        dialog.password_input.setText(request["password"])
        self.click(dialog.ok_button)
        self.wait(lambda: any(client.systems_list.item(i).text().endswith(": " + request["name"])
                              for i in range(client.systems_list.count())), "remote system added")
        item = next(client.systems_list.item(i) for i in range(client.systems_list.count())
                    if client.systems_list.item(i).text().endswith(": " + request["name"]))
        client.systems_list.setCurrentItem(item)
        self.wait(client.connect_button.isVisible, "Connect available")

    def remote_connection_attempt(self, request):
        client = self.ui.client_window
        browser = client.system_browser
        tabs = browser.remote_systems_tab_group
        before = tabs.count()
        self.wait(client.connect_button.isVisible, "Connect available")
        self.click(client.connect_button)
        if request.get("expect_error"):
            self.wait(lambda: client.connection_error_dialog is not None
                      and client.connection_error_dialog.isVisible(), "connection rejection")
            text = client.connection_error_dialog.findChild(
                self.widgets.QLabel, "connection_error_details").text()
            client.connection_error_dialog.close()
            assert tabs.count() == before
            self.wait(client.connect_button.isVisible, "Connect restored after rejection")
            return text
        self.wait(lambda: tabs.count() == before + 1, "remote connected")
        self.wait(client.connect_button.isHidden, "Connect hidden for connected system")
        tabs.setCurrentIndex(before)
        remote = tabs.currentWidget()
        if remote.has_credentials:
            item = client.navigation_list.findItems("Request Access", self.core.Qt.MatchFlag.MatchExactly)[0]
            self.wait(item.isHidden, "Request Access hidden for a logged-on remote")
        return True

    def remote_system_crud(self, request):
        client = self.ui.client_window
        self.ui.client_on_click()
        entries = client.systems_list

        def entry_named(name):
            return next((entries.item(index) for index in range(entries.count())
                         if entries.item(index).text().endswith(": " + name)), None)

        self.click(client.add_system_button)
        dialog = client.add_system_dialog
        assert dialog.user_name_input.placeholderText() == "first last"
        assert not dialog.user_name_input.text()
        assert dialog.password_input.echoMode() == self.widgets.QLineEdit.EchoMode.Password
        dialog.name_input.setText(request["name"])
        dialog.ip_input.setText(request["ip_address"])
        dialog.user_id_input.setText(request["user_id"])
        dialog.user_name_input.setText(request["user_name"])
        dialog.password_input.setText(request["password"])
        eye_button = next(button for button in dialog.password_input.findChildren(self.widgets.QToolButton)
                          if button.defaultAction() is dialog.password_input.visibility_action)
        self.click(eye_button)
        assert dialog.password_input.echoMode() == self.widgets.QLineEdit.EchoMode.Normal
        self.click(eye_button)
        assert dialog.password_input.echoMode() == self.widgets.QLineEdit.EchoMode.Password
        self.click(dialog.ok_button)
        self.wait(lambda: entry_named(request["name"]) is not None,
                  "server-confirmed remote system add")

        entries.setCurrentItem(entry_named(request["name"]))
        self.wait(lambda: client.update_system_button.isEnabled(), "remote system selection")
        self.click(client.update_system_button)
        dialog = client.update_system_dialog
        assert dialog.user_name_input.placeholderText() == "first last"
        assert dialog.password_input.echoMode() == self.widgets.QLineEdit.EchoMode.Password
        dialog.name_input.setText(request["updated_name"])
        dialog.ip_input.setText(request["updated_ip_address"])
        dialog.user_id_input.setText(request["updated_user_id"])
        dialog.user_name_input.setText(request["updated_user_name"])
        dialog.password_input.setText(request["updated_password"])
        eye_button = next(button for button in dialog.password_input.findChildren(self.widgets.QToolButton)
                          if button.defaultAction() is dialog.password_input.visibility_action)
        self.click(eye_button)
        assert dialog.password_input.echoMode() == self.widgets.QLineEdit.EchoMode.Normal
        self.click(dialog.ok_button)
        self.wait(lambda: entry_named(request["updated_name"]) is not None,
                  "server-confirmed remote system update")
        return {"updated": True}

    def remote_system_loaded(self, request):
        client = self.ui.client_window
        self.ui.client_on_click()
        entries = client.systems_list

        def entry_named(name):
            return next((entries.item(index) for index in range(entries.count())
                         if entries.item(index).text().endswith(": " + name)), None)

        self.wait(lambda: entry_named(request["name"]) is not None,
                  "remote system loaded after restart")
        entries.setCurrentItem(entry_named(request["name"]))
        self.wait(lambda: client.update_system_button.isEnabled(), "remote system selection")
        self.click(client.update_system_button)
        dialog = client.update_system_dialog
        assert dialog.password_input.echoMode() == self.widgets.QLineEdit.EchoMode.Password
        result = {
            "name": dialog.name_input.text(),
            "ip_address": dialog.ip_input.text(),
            "user_id": dialog.user_id_input.text(),
            "user_name": dialog.user_name_input.text(),
            "password_matches": dialog.password_input.text() == request["password"],
        }
        dialog.close()
        return result

    def remote_system_delete(self, request):
        client = self.ui.client_window
        self.ui.client_on_click()
        entries = client.systems_list
        self.wait(lambda: entries.count() == request["initial_count"], "remote systems loaded")
        item = entries.item(request["index"])
        removed = item.text()
        self.test.QTest.mouseClick(entries.viewport(), self.core.Qt.MouseButton.LeftButton,
                                   pos=entries.visualItemRect(item).center())
        self.wait(client.delete_system_button.isEnabled, "remote system selected")
        self.click(client.delete_system_button)
        self.wait(lambda: entries.count() == request["initial_count"] - 1,
                  "deleted system removed from list")
        self.wait(lambda: entries.currentRow() == (0 if entries.count() else -1),
                  "first remaining remote system selected")
        return {
            "count": entries.count(),
            "removed": removed,
            "selected": entries.currentItem().text() if entries.currentItem() else None,
            "first": entries.item(0).text() if entries.count() else None,
            "actions_enabled": [button.isEnabled() for button in (
                client.connect_button, client.update_system_button, client.delete_system_button)],
        }

    def six_degrees_search(self, request):
        client = self.ui.client_window
        self.ui.client_on_click()
        tab = client.search_tab
        search_index = client.tab_widget.indexOf(tab)
        self.wait(lambda: client.tab_widget.isTabVisible(search_index), "six degrees search service")
        client.tab_widget.setCurrentWidget(tab)
        tab.search_input.setText(request["term"])
        finished = []
        responses = []
        controller = self.context.get_controller("client_controller")
        changed = controller.search_model.search_model_changed

        def record():
            responses.append(controller.search_model.contents)
            if controller.search_model.is_final_result_set:
                finished.append(time.monotonic())

        changed.connect(record)
        try:
            started = time.monotonic()
            self.click(tab.search_button)
            self.wait(lambda: finished and tab.search_button.isEnabled(), "final six degrees search results",
                      timeout=request.get("timeout", 40))
        finally:
            changed.disconnect(record)
        return {"items": [tab.results_list.item(index).text() for index in range(tab.results_list.count())],
                "payloads": responses[-1], "seconds": finished[0] - started}

    def popup_placement(self, request):
        browser = self.ui.client_window.system_browser
        self.ui.client_window.tab_widget.setCurrentWidget(browser)
        view = browser.remote_systems_tab_group.currentWidget().messaging
        self.click(browser.button_bar.get_button("Messaging"))
        self.wait(view.new_topic_button.isVisible, "New Topic button")
        available = self.window.screen().availableGeometry()
        original = self.window.geometry()
        placements = []
        for x, y in request["dashboard_offsets"]:
            self.window.move(available.left() + x, available.top() + y)
            self.wait_until_geometry_settles(self.window)
            self.click(view.new_topic_button)
            dialog = view.add_topic_dialog
            self.wait(dialog.isVisible, "New Topic dialog")
            self.app.processEvents()
            placements.append({"dashboard": self.window.geometry().getRect(),
                               "client": self.ui.client_window.geometry().getRect(),
                               "popup": dialog.geometry().getRect(),
                               "screen": available.getRect()})
            dialog.close()
            self.wait(lambda: not dialog.isVisible(), "New Topic dialog closed")
        self.window.setGeometry(original)
        return placements

    def os_appearance(self, request):
        from PyQt6 import QtGui
        from utils.color_scheme import PALETTE_ROLES, load_color_scheme, status_color
        result = {"style": self.app.style().name(), "native_style": self.app.property("nativeStyle"),
                  "style_sheet": self.app.styleSheet(),
                  "window": self.window.grab().toImage().pixelColor(4, 4).name(), "appearances": {}}
        try:
            for appearance in request["appearances"]:
                # Stands in for the OS switching between light and dark, which installs a new palette.
                palette = QtGui.QPalette()
                for key, color in load_color_scheme(appearance).items():
                    if key in PALETTE_ROLES:
                        palette.setColor(PALETTE_ROLES[key], color)
                self.app.setPalette(palette)
                self.app.processEvents()
                result["appearances"][appearance] = {
                    "window": self.window.grab().toImage().pixelColor(4, 4).name(),
                    "attention": status_color("attention").name(),
                }
        finally:
            self.app.setPalette(QtGui.QPalette())
        return result

    def execute(self, request):
        action = request["action"]
        if action not in ("unified_window", "minimize_to_ribbon", "popup_placement", "os_appearance"):
            # Status and admin content lives in secondary windows; keep them open so their widgets lay out.
            for name in ("admin_host", "status_window"):
                window = getattr(self.ui, name, None)
                if window is not None and not window.isVisible():
                    window.show()
        if action == "os_appearance":
            return self.os_appearance(request)
        if action == "popup_placement":
            return self.popup_placement(request)
        if action == "avatar":
            return self.avatar(request)
        if action == "unified_window":
            return self.unified_window()
        if action == "minimize_to_ribbon":
            return self.minimize_to_ribbon()
        if action == "network_messages":
            return self.network_messages()
        if action == "client_service_visibility":
            client = self.ui.client_window
            browser = client.system_browser
            client.tab_widget.setCurrentWidget(browser)
            remote = browser.remote_systems_tab_group.currentWidget()
            self.wait(lambda: "availableServices" in remote.welcome.session.available_services_model.contents,
                      "client services loaded")
            navigation = {
                label: not button.isHidden()
                for label, button in browser.button_bar.buttons.items()
                if label != "Disconnect"
            }
            controls = {}
            for label, name, button in (
                    ("Chat", "new_room", remote.chat.new_room_button),
                    ("Messaging", "new_topic", remote.messaging.new_topic_button),
                    ("Notifications", "compose_notification",
                     remote.notifications.notifications_dash.compose_button)):
                if navigation[label]:
                    self.click(browser.button_bar.get_button(label))
                    controls[name] = button.isVisible()
                else:
                    controls[name] = False
            return {"navigation": navigation, "controls": controls,
                    "outside_client_filtered":
                        self.ui.notif_window.compose_button.property("serviceAvailable") is not None}
        if action == "available_services":
            session = self.context.get_local_session()
            refreshed = []
            changed = session.available_services_model.available_services_model_changed
            callback = lambda: refreshed.append(True)
            changed.connect(callback)
            try:
                session.get_available_services()
                self.wait(lambda: bool(refreshed), "authorized available services response")
                return session.available_services_model.contents["availableServices"]
            finally:
                changed.disconnect(callback)
        if action == "compact_pages":
            from tests.view.test_compact_pages import assert_controls_contained

            self.ui.admin_on_click()
            admin = self.ui.admin_window
            host = self.ui.admin_host
            client = self.ui.client_window
            browser = client.system_browser
            remote = browser.remote_systems_tab_group.currentWidget()
            assert admin.parentWidget() is not None and host.isAncestorOf(admin)
            original_window = self.window.size()
            original_host = host.size()
            results = []
            try:
                host.show()
                for index in range(admin.tab_widget.count()):
                    admin.tab_widget.setCurrentIndex(index)
                    page = admin.tab_widget.currentWidget()
                    for width in (520, 900):
                        host.resize(width, 700)
                        self.test.QTest.qWait(150)
                        assert_controls_contained(page)
                        for scroll in page.findChildren(self.widgets.QScrollArea):
                            assert scroll.verticalScrollBarPolicy() == self.core.Qt.ScrollBarPolicy.ScrollBarAlwaysOff
                            assert scroll.horizontalScrollBarPolicy() == self.core.Qt.ScrollBarPolicy.ScrollBarAlwaysOff
                    results.append(admin.tab_widget.tabText(index))
                client.tab_widget.setCurrentWidget(browser)
                for name in ("Welcome", "Messaging"):
                    self.click(browser.button_bar.get_button(name))
                    page = remote.welcome if name == "Welcome" else remote.messaging
                    self.wait(page.isVisible, name + " page")
                    for width in (700, 1000):
                        self.window.resize(width, 800)
                        self.test.QTest.qWait(150)
                        assert_controls_contained(page)
                    results.append(name)
                return results
            finally:
                self.window.resize(original_window)
                host.resize(original_host)
        if action == "admin_user_save":
            return self.admin_user_save(request)
        if action in {"admin_users_load", "admin_user_delete"}:
            return self.admin_users_load(request)
        if action == "role_authorization":
            return self.role_authorization(request)
        if action == "admin_property_group":
            return self.admin_property_group(request)
        if action == "duplicate_registration":
            from controller.access_request_controller import AccessRequestController
            from controller.services.access_request_service import AccessRequestService
            from view.custom_ui_components.remote_client.views.access_request_view import AccessRequestView

            session = self.context.get_local_session()
            controller = AccessRequestController(AccessRequestService(session.network))
            view = AccessRequestView(session.id, controller, self.context.get_controller("client_controller"))
            try:
                view.show()
                self.wait(lambda: view.form_fields is not None, "Access request form")
                for field, value in zip(view.form_fields, ("Existing", "User", "live@example.com", "Please grant access")):
                    if isinstance(field, self.widgets.QLineEdit):
                        field.setText(value)
                    else:
                        field.setPlainText(value)
                self.test.QTest.mouseClick(view.submit_button, self.core.Qt.MouseButton.LeftButton)
                self.wait(lambda: "already exists" in view.error_label.text(), "Duplicate name error")
                error = view.error_label.text()
                assert view.isVisible()
                assert view.form_fields[2].text() == "live@example.com"
                view.form_fields[0].setText("UniqueLive")
                self.test.QTest.mouseClick(view.submit_button, self.core.Qt.MouseButton.LeftButton)
                self.wait(lambda: session.registration_form_model.is_accepted is True and not view.isVisible(),
                          "Corrected access request")
                assert not view.isVisible()
                return {"error": error, "corrected": True}
            finally:
                view.close()
                view.deleteLater()

        if action == "guest_access_request":
            return self.guest_access_request(request)
        if action == "accepted_user_role":
            return self.accepted_user_role(request)
        if action == "review_registration":
            return self.review_registration(request["approve"])
        if action == "await_registration_notification":
            model = self.context.get_local_session().notification_model

            def pending():
                return next((notice for notice in model.contents if notice.subject == "Request for Access"), None)

            self.wait(lambda: pending() is not None, "automatic registration notification", timeout=35)
            return pending().id
        if action == "remote_connection_setup":
            return self.remote_connection_setup(request)
        if action == "remote_connection_attempt":
            return self.remote_connection_attempt(request)
        if action == "remote_connection_lost":
            client = self.ui.client_window
            self.wait(client.connect_button.isVisible, "Connect restored after connection loss")
            self.wait(lambda: client.connection_error_dialog is not None
                      and client.connection_error_dialog.isVisible(), "connection lost notification")
            details = client.connection_error_dialog.findChild(
                self.widgets.QLabel, "connection_error_details").text()
            client.connection_error_dialog.close()
            assert client.system_browser.remote_systems_tab_group.count() == 1
            return details
        if action == "remote_connection_disconnect":
            client = self.ui.client_window
            self.click(client.system_browser.button_bar.get_button("Disconnect"))
            self.wait(client.connect_button.isVisible, "Connect restored after disconnect")
            return True
        if action == "remote_system_crud":
            return self.remote_system_crud(request)
        if action == "remote_system_loaded":
            return self.remote_system_loaded(request)
        if action == "remote_system_delete":
            return self.remote_system_delete(request)
        if action == "six_degrees_search":
            return self.six_degrees_search(request)

        if action == "administrator_tab_label":
            self.ui.admin_on_click()
            admin_tabs = self.ui.admin_window.tab_widget
            system_tab = next(admin_tabs.widget(index) for index in range(admin_tabs.count())
                              if admin_tabs.tabText(index) == "System")
            self.wait(lambda: system_tab.system_properties is not None, "System properties load")
            system_name = system_tab.system_properties.get_system_name()[1]
            client_tabs = self.ui.client_window.system_browser.remote_systems_tab_group
            administrator_index = next(
                index for index in range(client_tabs.count())
                if client_tabs.widget(index).is_administrator)
            expected = "Administrator: {}".format(system_name)
            self.wait(lambda: client_tabs.tabText(administrator_index) == expected,
                      "Administrator tab system name")
            return {"system_name": system_name, "tab_text": client_tabs.tabText(administrator_index)}
        if action == "compact_state":
            controller = self.context.get_controller("main_controller")
            session = self.context.get_local_session()
            settings = self.core.QSettings(
                self.core.QSettings.defaultFormat(), self.core.QSettings.Scope.UserScope, "SubSpace", "Maintenance")
            settings.sync()
            return {"last_compact": controller.last_compact,
                    "persisted": settings.value(
                        "last_compact/{}:{}".format(session.address, session.port), "", type=str),
                    "settings_file": settings.fileName(),
                    "retention_days": controller.chat_room_retention_days,
                    "pending": controller.compact_pending,
                    "rendered": self.ui.last_compact_value.text()}
        if action == "compact_database":
            controller = self.context.get_controller("main_controller")
            completed = []
            callback = lambda *args: completed.append(args)
            controller.compact_completed.connect(callback)
            try:
                previous = controller.last_compact
                if request.get("expect_denied"):
                    assert not self.ui.compact_button.isEnabled()
                    controller.compact_database()
                else:
                    self.wait(lambda: self.ui.compact_button.isEnabled(), "compact permission")
                    self.wait(lambda: self.ui.system_status_scroll.isVisible(), "system status panel")
                    self.ui.system_status_scroll.ensureWidgetVisible(self.ui.compact_button)
                    self.app.processEvents()

                    def confirm():
                        dialog = self.app.activeModalWidget()
                        assert isinstance(dialog, self.widgets.QMessageBox)
                        button = self.widgets.QMessageBox.StandardButton.No if request.get("cancel") else self.widgets.QMessageBox.StandardButton.Yes
                        dialog.button(button).click()

                    self.core.QTimer.singleShot(100, confirm)
                    self.click(self.ui.compact_button)
                    if request.get("cancel"):
                        assert not completed
                        assert not controller.compact_pending
                        return {"cancelled": True, "previous": previous,
                                "last_compact": controller.last_compact}
                self.wait(lambda: bool(completed), "compact result", timeout=65)
                return {"success": completed[-1][0], "message": completed[-1][1],
                        "previous": previous, "last_compact": controller.last_compact,
                        "rendered": self.ui.last_compact_value.text()}
            finally:
                controller.compact_completed.disconnect(callback)
        if action == "responsive_buttons":
            return self.responsive_buttons()
        if action == "role_permissions_create":
            return self.role_permissions(request)
        if action.startswith("plugins_"):
            return self.plugins(request)
        if action.startswith("welcome_template_") or action == "welcome_rendered":
            return self.welcome_template(request)
        if action.startswith("welcome_feed_"):
            return self.welcome_feed(request)
        if action.startswith("system_images_") or action == "system_properties_save":
            return self.system_images(request)
        if action.startswith("client_files_"):
            return self.client_files(request)
        if action.startswith("files_"):
            return self.files(request)
        if action in {"user_list", "observe_user_list", "user_list_disable_push", "user_list_disable_poll",
                      "force_offline", "force_offline_available", "force_offline_enabled", "connection_state"}:
            return self.force_offline(request)
        if action.startswith("notification_"):
            return self.user_notifications(request)
        if action.startswith("addressed_"):
            return self.addressed_messages(request)
        if action.startswith("board_"):
            return self.message_board(request)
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
            self.wait(lambda: {key: controller.system_status_model.contents.get(key) for key in expected}
                      == expected, f"server counts {expected}")
            self.wait(lambda: {
                "connectedUsers": int(self.ui.connected_users_value.text()),
                "loggedInUsers": int(self.ui.logged_in_users_value.text()),
                "notLoggedInUsers": int(self.ui.not_logged_in_users_value.text()),
            } == expected, "rendered server counts")
            return expected
        if action == "server_version":
            self.wait(lambda: self.ui.system_status_panel.isVisible()
                      and self.ui.server_version_value.text() == request["expected"],
                      f"server version {request['expected']}")
            controller = self.context.get_controller("main_controller")
            return {"rendered": self.ui.server_version_value.text(), "session": controller.server_version,
                    "is_label": isinstance(self.ui.server_version_value, self.widgets.QLabel)}
        if action == "system_statistics":
            expected = request["expected"]
            file_keys = ("totalFiles", "uploadsToday", "downloadsToday")
            keys = ("totalUsers", "totalMessages", "totalChatRooms", "databaseSizeBytes", "databasePath") + tuple(
                key for key in file_keys if key in expected)
            controller = self.context.get_controller("main_controller")
            controller.request_system_status()

            def statistics():
                contents = controller.system_status_model.contents or {}
                return {key: contents.get(key) for key in keys}

            def rendered():
                return {
                    **{key: value.text() for key, value in (
                        ("totalFiles", self.ui.total_files_value),
                        ("uploadsToday", self.ui.uploads_today_value),
                        ("downloadsToday", self.ui.downloads_today_value)) if key in expected},
                    "totalUsers": self.ui.total_users_value.text(),
                    "totalMessages": self.ui.total_messages_value.text(),
                    "totalChatRooms": self.ui.total_chat_rooms_value.text(),
                    "databaseSize": self.ui.database_size_value.text(),
                    "databasePath": self.ui.database_path_value.text(),
                    "databasePathToolTip": self.ui.database_path_value.toolTip(),
                }

            self.wait(lambda: {key: statistics()[key] for key in expected} == expected,
                      f"server statistics {expected}")
            def rendered_matches_statistics():
                current = statistics()
                values = rendered()
                count_keys = ("totalUsers", "totalMessages", "totalChatRooms") + tuple(
                    key for key in file_keys if key in expected)
                return (all(values[key] == str(current[key]) for key in count_keys)
                        and values["databaseSize"] == format_byte_size(current["databaseSizeBytes"])
                        and values["databasePath"] == current["databasePath"]
                        and values["databasePathToolTip"] == current["databasePath"])

            self.wait(rendered_matches_statistics, "rendered statistics")
            return {"statistics": statistics(), "rendered": rendered()}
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
        if action == "room_kicked":
            session = self.context.get_local_session()
            wanted = (session.id, str(request["room_id"]))
            self.wait(lambda: wanted in self.room_kick_events, "pushed room removal")
            return all(str(room["id"]) != wanted[1] for room in session.chat_model.joined_rooms)
        if action == "room_deleted":
            session = self.context.get_local_session()
            wanted = (session.id, str(request["room_id"]))
            self.wait(lambda: wanted in self.room_deletion_events, "pushed room deletion")
            model = session.chat_model
            assert all(str(room["id"]) != wanted[1] for rooms in (
                model.created_rooms, model.joined_rooms, model.administrator_rooms) for room in rooms)
            assert not model.messages_for_room(wanted[1])
            if request.get("active"):
                view = self.ui.client_window.system_browser.remote_systems_tab_group.currentWidget().chat
                self.wait(lambda: all(view.rooms_list.item(index).room_key != wanted[1]
                                      for index in range(view.rooms_list.count())), "deleted room removed from UI")
                assert view.active_room_label.text() == "Select a chat room"
                assert view.messages_list.count() == view.members_list.count() == 0
                assert not view.send_button.isEnabled()
            return True
        if action == "no_polling":
            self.wait(lambda: self.context.get_local_session().chat_model.push_enabled,
                      "confirmed push capabilities")
            snapshots = self.requests.count("GET_ROOM_MESSAGES_WITH_READ_POSITION")
            self.test.QTest.qWait(3500)
            assert "GET_MESSAGES" not in self.requests
            assert self.requests.count("GET_ROOM_MESSAGES_WITH_READ_POSITION") == snapshots
            return True
        view = self.chat_view()
        self.wait(lambda: view.session.chat_model.push_enabled, "push enabled")
        if action == "admin_open_room":
            room_id = str(request["room_id"])

            def administrator_room():
                return next((
                    view.rooms_list.item(index) for index in range(view.rooms_list.count())
                    if getattr(view.rooms_list.item(index), "administrator_access", False)
                    and str(view.rooms_list.item(index).data(self.core.Qt.ItemDataRole.UserRole)) == room_id
                ), None)

            self.wait(lambda: administrator_room() is not None, "administrator-visible room list")
            item = administrator_room()
            view.select_room(room_id)
            self.wait(lambda: view.active_room_label.text() == item.text()
                       and not view.send_button.isEnabled()
                       and not view.message_input.isEnabled(), "read-only administrator room")
            return {"send_enabled": view.send_button.isEnabled(),
                    "input_enabled": view.message_input.isEnabled()}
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
                        user_id = item.data(self.core.Qt.ItemDataRole.UserRole)
                        if user_id in wanted:
                            item.setSelected(True)
                            selected.add(user_id)
                    if selected != wanted:
                        raise RuntimeError(f"Missing invitees: {wanted - selected}")
                    buttons = dialog.findChild(self.widgets.QDialogButtonBox)
                    self.click(buttons.button(self.widgets.QDialogButtonBox.StandardButton.Ok))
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
        if action == "member_selection_after_refresh":
            target_id = str(request["user_id"])

            def target_item():
                return next((view.members_list.item(index)
                             for index in range(view.members_list.count())
                             if str(view.members_list.item(index).data(self.core.Qt.ItemDataRole.UserRole)) == target_id),
                            None)

            self.chat_action("GET_ROOM_MEMBERS", view.refresh_room_members)
            self.test.QTest.qWait(100)
            self.wait(lambda: target_item() is not None, "room member list")
            item = target_item()
            self.test.QTest.mouseClick(
                view.members_list.viewport(), self.core.Qt.MouseButton.LeftButton,
                pos=view.members_list.visualItemRect(item).center())
            assert view.members_list.currentItem().data(self.core.Qt.ItemDataRole.UserRole) == target_id
            assert view.kick_member_button.isEnabled()
            offset = len(self.completed)
            requests = self.requests.count("GET_ROOM_MEMBERS")
            self.wait(lambda: self.requests.count("GET_ROOM_MEMBERS") > requests and
                      any(result[1] == "GET_ROOM_MEMBERS" and result[3] == "OK"
                          for result in self.completed[offset:]),
                      "automatic member refresh")
            self.test.QTest.qWait(100)
            selected = view.members_list.selectedItems()
            return {"selected_user_id": selected[0].data(self.core.Qt.ItemDataRole.UserRole) if selected else None,
                    "kick_enabled": view.kick_member_button.isEnabled()}
        if action == "kick_user":
            room_id = str(request["room_id"])
            target_id = str(request["user_id"])
            view.select_room(room_id)

            def target_item():
                return next((view.members_list.item(index)
                             for index in range(view.members_list.count())
                             if str(view.members_list.item(index).data(self.core.Qt.ItemDataRole.UserRole)) == target_id),
                            None)

            self.wait(lambda: target_item() is not None, "room member list")
            view.members_list.setCurrentItem(target_item())
            errors = []

            def confirm_removal():
                try:
                    dialog = self.app.activeModalWidget()
                    if not isinstance(dialog, self.widgets.QMessageBox):
                        raise RuntimeError("Expected the remove-member confirmation dialog")
                    self.click(dialog.button(self.widgets.QMessageBox.StandardButton.Yes))
                except Exception:
                    errors.append(traceback.format_exc())
                    dialog = self.app.activeModalWidget()
                    if dialog is not None:
                        dialog.reject()

            def trigger():
                self.core.QTimer.singleShot(0, confirm_removal)
                self.click(view.kick_member_button)
                if errors:
                    raise RuntimeError(errors[0])

            return self.chat_action("KICK_ROOM_MEMBER", trigger)
        if action == "kick_permission":
            room_id = str(request["room_id"])
            target_id = str(request["user_id"])
            view.select_room(room_id)
            self.chat_action("GET_ROOM_MEMBERS", view.refresh_room_members)
            self.wait(lambda: any(
                str(view.members_list.item(index).data(self.core.Qt.ItemDataRole.UserRole)) == target_id
                for index in range(view.members_list.count())), "kick target in member list")
            view.members_list.setCurrentItem(next(
                view.members_list.item(index) for index in range(view.members_list.count())
                if str(view.members_list.item(index).data(self.core.Qt.ItemDataRole.UserRole)) == target_id))
            return view.kick_member_button.isVisible() and view.kick_member_button.isEnabled()
        if action == "kick_request_rejected":
            from uuid import uuid4
            from controller.services.messaging.MessageCreator import MessageCreator
            from controller.services.messaging.MessageMatcher import MessageMatcherBuilder
            session = view.session
            request_id = str(uuid4())
            responses = []
            session.network.add_message_listener(
                MessageMatcherBuilder(False).having("requestId", request_id).build(),
                lambda response: responses.append(json.loads(response)), is_transient=True)
            session.network.send_bytes(MessageCreator.create_socket_message(
                request_id, "ChatComponent", "KICK_ROOM_MEMBER", json.dumps({
                    "roomId": int(request["room_id"]), "fromUserId": int(session.user_id),
                    "targetUserId": int(request["user_id"])})))
            self.wait(lambda: responses, "rejected kick response")
            return responses[0]["responseCode"]
        if action == "room_delete_enabled":
            view.select_room(str(request["room_id"]))
            return view.delete_room_button.isEnabled()
        if action == "leave_room":
            from unittest.mock import patch

            room_id = str(request["room_id"])
            view.select_room(room_id)
            box = self.widgets.QMessageBox
            with patch.object(box, "question", return_value=box.StandardButton.Yes):
                self.chat_action("LEAVE_ROOM", lambda: self.click(view.leave_room_button))
            self.wait(lambda: not view.send_button.isEnabled() and not view.leave_room_button.isEnabled(),
                      "composer disabled after leaving room")
            return room_id
        if action == "delete_selected_room":
            room_id = str(request["room_id"])
            selected = view.rooms_list.currentItem()
            assert selected is not None and selected.room_key == room_id
            assert view.delete_room_button.isEnabled()
            errors = []

            def confirm_deletion():
                try:
                    dialog = self.app.activeModalWidget()
                    if not isinstance(dialog, self.widgets.QMessageBox):
                        raise RuntimeError("Expected the delete-room confirmation dialog")
                    assert "all of its messages" in dialog.text()
                    button = self.widgets.QMessageBox.StandardButton.No if request.get("cancel") else self.widgets.QMessageBox.StandardButton.Yes
                    self.click(dialog.button(button))
                except Exception:
                    errors.append(traceback.format_exc())
                    dialog = self.app.activeModalWidget()
                    if dialog is not None:
                        dialog.reject()

            def trigger():
                self.core.QTimer.singleShot(0, confirm_deletion)
                self.click(view.delete_room_button)
                if errors:
                    raise RuntimeError(errors[0])

            if request.get("cancel"):
                offset = len(self.completed)
                trigger()
                assert not any(result[1] == "DELETE_ROOM" for result in self.completed[offset:])
                return None
            deleted = self.chat_action("DELETE_ROOM", trigger)
            self.wait(lambda: all(view.rooms_list.item(index).room_key != room_id
                                  for index in range(view.rooms_list.count())), "deleted room removed from list")
            assert not view.delete_room_button.isEnabled()
            assert not view.send_button.isEnabled()
            return deleted
        if action == "join_selected_room":
            room_id = str(request["room_id"])
            selected = view.rooms_list.currentItem()
            assert selected is not None and selected.room_key == room_id
            joined = self.chat_action("JOIN_ROOM", lambda: self.click(view.join_room_button))
            self.wait(lambda: view.send_button.isEnabled() and view.message_input.isEnabled(),
                      "joined administrator room composer")
            return joined
        if action == "join_room_rejected":
            view.rooms_list.setCurrentItem(None)
            offset = len(self.completed)
            warnings = []
            timer = self.core.QTimer(view)

            def dismiss_warning():
                dialog = self.app.activeModalWidget()
                if isinstance(dialog, self.widgets.QMessageBox):
                    warnings.append(dialog.text())
                    self.click(dialog.button(self.widgets.QMessageBox.StandardButton.Ok))

            timer.timeout.connect(dismiss_warning)
            timer.start(25)
            try:
                self.text_dialog(view.join_room_button, str(request["room_id"]))
                self.wait(lambda: any(result[1] == "JOIN_ROOM" for result in self.completed[offset:]),
                          "rejected room join")
            finally:
                timer.stop()
                timer.deleteLater()
            response = next(result for result in self.completed[offset:] if result[1] == "JOIN_ROOM")
            assert response[3] == "BAD_REQUEST", response
            assert warnings
            assert str(request["room_id"]) not in {
                str(room["id"]) for room in view.session.chat_model.joined_rooms}
            self.wait(lambda: bool(view.status_label.text()), "visible room join error")
            return response[3]
        if action == "join_room":
            room_id = self.chat_action(
                "JOIN_ROOM", lambda: self.text_dialog(view.join_room_button, request["room_id"]))
            self.wait(lambda: view.send_button.isEnabled(), "joined room selection")
            return room_id
        if action == "send":
            self.wait(lambda: view.send_button.isEnabled(), "chat composer")
            view.message_input.setFocus()
            view.message_input.insert(request["message"])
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
        if action == "visible_read_position":
            def visible_id():
                item = view.messages_list.itemAt(
                    5, max(0, view.messages_list.viewport().height() - 2))
                if item is None and view.messages_list.count():
                    item = view.messages_list.item(view.messages_list.count() - 1)
                return int(item.data(self.core.Qt.ItemDataRole.UserRole)) if item is not None else 0

            if "expected" in request:
                self.wait(lambda: visible_id() == request["expected"], "restored bottom message")
            return {
                "visible": visible_id(),
                "stored": view.session.chat_model.last_read_message_id_for_room(
                    str(request["room_id"])),
            }
        if action == "scroll_chat":
            if "message_id" in request:
                message_id = str(request["message_id"])
                item = next((view.messages_list.item(index)
                             for index in range(view.messages_list.count())
                             if view.messages_list.item(index).data(self.core.Qt.ItemDataRole.UserRole) == message_id), None)
                assert item is not None, f"Chat message {message_id} not rendered"
                view.messages_list.scrollToItem(item, self.widgets.QListWidget.ScrollHint.PositionAtBottom)
            else:
                view.messages_list.scrollToBottom()
            return None
        if action in ("scroll_into_chat_message", "chat_scroll_position"):
            message_id = str(request["message_id"])

            def find_item():
                found = next((view.messages_list.item(index)
                              for index in range(view.messages_list.count())
                              if view.messages_list.item(index).data(self.core.Qt.ItemDataRole.UserRole) == message_id),
                             None)
                assert found is not None, f"Chat message {message_id} not rendered"
                return found

            scrollbar = view.messages_list.verticalScrollBar()
            viewport_height = view.messages_list.viewport().height()
            if action == "scroll_into_chat_message":
                rect = view.messages_list.visualItemRect(find_item())
                assert rect.height() > 2 * viewport_height, "Chat bubble is not taller than the transcript"
                # Show the middle of the bubble with both of its edges off screen, as a reader would.
                scrollbar.setValue(scrollbar.value() + rect.top() + rect.height() // 2 - viewport_height // 2)
                self.app.processEvents()
            rect = view.messages_list.visualItemRect(find_item())
            return {"value": scrollbar.value(), "maximum": scrollbar.maximum(), "item_top": rect.top(),
                    "item_bottom": rect.bottom(), "viewport_height": viewport_height}
        if action == "chat_scroll_bounds":
            assert view.messages_list.count() > 0
            assert view.messages_list.geometry().bottom() < view.message_input.geometry().top()
            if request.get("scroll_to_top"):
                view.messages_list.scrollToTop()
            scrollbar = view.messages_list.verticalScrollBar()
            first = view.messages_list.visualItemRect(view.messages_list.item(0))
            return {"minimum": scrollbar.minimum(), "maximum": scrollbar.maximum(),
                    "value": scrollbar.value(), "first_top": first.top(),
                    "first_height": first.height(), "viewport_height": view.messages_list.viewport().height()}
        if action == "chat_message_styles":
            messages = view.session.chat_model.messages_for_room(str(request["room_id"]))
            transcript = view.messages_list
            assert transcript.count() == len(messages)
            styles = [{"sender": str(message["fromUserId"]),
                       "color": transcript.item(index).foreground().color().name(),
                       "alignment": "right" if transcript.item(index).textAlignment() &
                       self.core.Qt.AlignmentFlag.AlignRight else "left"}
                      for index, message in enumerate(messages)]
            scroll = transcript.verticalScrollBar()
            previous_position = scroll.value()
            try:
                for index in range(max(0, len(styles) - 2), len(styles)):
                    item = transcript.item(index)
                    transcript.scrollToItem(item, self.widgets.QListWidget.ScrollHint.PositionAtBottom)
                    viewport = transcript.viewport()
                    image = viewport.grab().toImage().scaled(viewport.size())
                    y = transcript.visualItemRect(item).bottom() - 7
                    assert 0 <= y < image.height(), "Message bubble is outside the visible transcript"
                    left, right = 24, viewport.width() - 25
                    inside, outside = (right, left) if styles[index]["alignment"] == "right" else (left, right)
                    styles[index]["bubble"] = image.pixelColor(inside, y).name()
                    styles[index]["opposite_side"] = image.pixelColor(outside, y).name()
            finally:
                scroll.setValue(previous_position)
            return styles
        raise ValueError(f"Unknown UI command: {action}")
