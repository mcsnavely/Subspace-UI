# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from unittest.mock import Mock

from controller.services.session.session_factory import SessionFactory
from model.notification_model import NotificationModel
from view.custom_ui_components.notifications.notification_widget import NotificationsDash


def test_temporary_alert_is_rendered_and_dismissed_without_server_actions(qtbot, monkeypatch):
    session = Mock()
    session.user_id = "2"
    session.notification_model = NotificationModel()
    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _: session)
    controller = Mock()
    view = NotificationsDash(session.id, controller)
    qtbot.addWidget(view)
    view.show()
    session.notification_model.show_addressed_message_alert(2)
    qtbot.waitUntil(lambda: view.notif_list.count() == 1)
    assert "2 unread message(s)" in view.text_area.toPlainText()
    assert view.delete_button.toolTip() == "Dismiss notification"
    assert not view.mark_unread_button.isEnabled()
    controller.mark_notification.assert_not_called()
    controller.request_notifications.assert_not_called()
    session.notification_model.contents = []
    qtbot.waitUntil(lambda: view.notif_list.count() == 1)
    view.delete_notification()
    qtbot.waitUntil(lambda: view.notif_list.count() == 0)
    controller.delete_notifications.assert_not_called()
