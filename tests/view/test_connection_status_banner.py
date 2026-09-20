from PyQt5 import QtCore

from view.custom_ui_components.remote_client.remote_client_content_container import ConnectionStatusBanner


def test_connection_status_banner_loads_and_resets_local_history(qtbot, tmp_path):
    settings = QtCore.QSettings(str(tmp_path / "connection-stats.ini"), QtCore.QSettings.IniFormat)
    settings_key = "connectionStats/addressBook-7/lastConnectionStartedAt"
    duration_key = "connectionStats/addressBook-7/lastConnectionDurationSeconds"
    previous_connection = QtCore.QDateTime(2026, 9, 19, 14, 30, 5)
    settings.setValue(settings_key, previous_connection.toString(QtCore.Qt.ISODate))
    settings.setValue(duration_key, 3723)

    banner = ConnectionStatusBanner("addressBook-7", settings=settings)
    qtbot.addWidget(banner)
    banner.show()

    assert banner.connection_start_label.text().startswith("Connected: ")
    assert banner.connection_duration_label.text() == "Duration: 00:00:00"
    assert banner.last_connection_label.text() == "Last connection: 2026-09-19 14:30:05"
    assert banner.last_connection_duration_label.text() == "Last duration: 01:02:03"
    assert banner.maximumHeight() < 80
    assert settings.value(settings_key, "", type=str) == previous_connection.toString(QtCore.Qt.ISODate)

    qtbot.waitUntil(
        lambda: banner.connection_duration_label.text() == "Duration: 00:00:01",
        timeout=2500)

    qtbot.mouseClick(banner.reset_button, QtCore.Qt.LeftButton)

    assert banner.last_connection_label.text() == "Last connection: Never"
    assert banner.last_connection_duration_label.text() == "Last duration: Never"
    assert not settings.contains(settings_key)
    assert not settings.contains(duration_key)


def test_connection_status_banner_saves_duration_when_stopped(qtbot, tmp_path):
    settings = QtCore.QSettings(str(tmp_path / "connection-stats.ini"), QtCore.QSettings.IniFormat)
    timestamp_key = "connectionStats/addressBook-8/lastConnectionStartedAt"
    duration_key = "connectionStats/addressBook-8/lastConnectionDurationSeconds"
    banner = ConnectionStatusBanner("addressBook-8", settings=settings)
    qtbot.addWidget(banner)

    qtbot.waitUntil(lambda: banner.connection_duration_label.text() == "Duration: 00:00:01", timeout=2500)
    banner.stop()

    assert settings.contains(timestamp_key)
    assert settings.value(duration_key, -1, type=int) >= 1