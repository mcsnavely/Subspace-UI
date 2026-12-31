# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtCore, QtWidgets

from view.custom_ui_components.remote_client.remote_client_content_container import ConnectionStatusBanner


def test_connection_status_banner_compact_history_without_reset(qtbot, tmp_path):
    settings = QtCore.QSettings(str(tmp_path / "connection-stats.ini"), QtCore.QSettings.Format.IniFormat)
    settings_key = "connectionStats/addressBook-7/lastConnectionStartedAt"
    duration_key = "connectionStats/addressBook-7/lastConnectionDurationSeconds"
    previous_connection = QtCore.QDateTime(2026, 9, 19, 14, 30, 5)
    settings.setValue(settings_key, previous_connection.toString(QtCore.Qt.DateFormat.ISODate))
    settings.setValue(duration_key, 3723)

    banner = ConnectionStatusBanner("addressBook-7", settings=settings)
    qtbot.addWidget(banner)
    banner.resize(320, banner.sizeHint().height())
    banner.show()

    assert banner.connection_start_label.text().startswith("Connected: ")
    assert banner.connection_duration_label.text() == "00:00:00"
    assert banner.last_connection_label.text() == "Previous: 26-09-19 14:30"
    assert banner.last_connection_label.toolTip() == "Last connection: 2026-09-19 14:30:05"
    assert banner.last_connection_duration_label.text() == "01:02:03"
    assert banner.height() <= 52
    assert not banner.findChildren(QtWidgets.QPushButton)
    assert banner.connection_start_label.y() == banner.connection_duration_label.y()
    assert banner.last_connection_label.y() == banner.last_connection_duration_label.y()
    assert banner.last_connection_label.y() > banner.connection_start_label.y()
    assert settings.value(settings_key, "", type=str) == previous_connection.toString(QtCore.Qt.DateFormat.ISODate)

    qtbot.waitUntil(
        lambda: banner.connection_duration_label.text() == "00:00:01",
        timeout=2500)

    assert settings.value(duration_key, type=int) == 3723


def test_connection_status_banner_saves_duration_when_stopped(qtbot, tmp_path):
    settings = QtCore.QSettings(str(tmp_path / "connection-stats.ini"), QtCore.QSettings.Format.IniFormat)
    timestamp_key = "connectionStats/addressBook-8/lastConnectionStartedAt"
    duration_key = "connectionStats/addressBook-8/lastConnectionDurationSeconds"
    banner = ConnectionStatusBanner("addressBook-8", settings=settings)
    qtbot.addWidget(banner)

    qtbot.waitUntil(lambda: banner.connection_duration_label.text() == "00:00:01", timeout=2500)
    banner.stop()

    assert settings.contains(timestamp_key)
    assert settings.value(duration_key, -1, type=int) >= 1