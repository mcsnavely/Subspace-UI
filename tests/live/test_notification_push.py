# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from tests.live.test_user_notifications import parameters, saved_notification, wait_for_notification


def test_notification_push_only_sends_nonempty_lists(live_cluster):
    sender, recipient, unrelated = live_cluster.clients
    users = live_cluster.users

    for client in live_cluster.clients:
        client.command("notification_prepare")
        assert client.command("notification_push_snapshot") == []
    recipient.command("notification_push_quiet", baseline=0)

    subject = "Nonempty notification push regression"
    message = "Delivered over the real server socket."
    sender.command("notification_send", subject=subject, message=message,
                   recipients={users[1]["user_id"]: "ONLINE"})
    notification_id = saved_notification(
        live_cluster, subject, message, users[0]["user_id"], [users[1]["user_id"]])
    args = parameters(notification_id, subject, message, users[0]["user_id"])
    wait_for_notification(recipient, require_event=True, unread=True, **args)
    pushes = recipient.command("notification_push_snapshot")
    assert pushes and all(count == 1 for count in pushes)
    assert sender.command("notification_push_snapshot") == []
    assert unrelated.command("notification_push_snapshot") == []

    recipient.command("notification_delete", **args)
    # Complete an explicit empty-list refresh before taking the baseline so any
    # already-in-flight push from before deletion has been processed.
    recipient.command("notification_absent", subject=subject)
    baseline = len(recipient.command("notification_push_snapshot"))
    recipient.command("notification_push_quiet", baseline=baseline)
    assert sender.command("notification_push_snapshot") == []
    assert unrelated.command("notification_push_snapshot") == []
