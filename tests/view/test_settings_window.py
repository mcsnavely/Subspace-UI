# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from unittest.mock import Mock

import pytest
from PyQt6 import QtCore, QtGui, QtWidgets

from controller.client_controller import ClientController
from controller.services.session.session_factory import SessionFactory
from utils.avatar import encode_avatar_image
from utils.theme_files import read_active_theme
from view.dialog.settings_window import ProfileSystem, SettingsWindow


@pytest.fixture
def themed_app(qapp):
    style = qapp.style().objectName()
    palette = QtGui.QPalette(qapp.palette())
    stylesheet = qapp.styleSheet()
    status_colors = qapp.property("statusColors")
    native_style = qapp.property("nativeStyle")
    active = qapp.property("activeColorScheme")
    yield qapp
    qapp.setProperty("nativeStyle", native_style)
    qapp.setStyle(style)
    qapp.setPalette(palette)
    qapp.setStyleSheet(stylesheet)
    qapp.setProperty("statusColors", status_colors)
    qapp.setProperty("activeColorScheme", active)


@pytest.fixture
def config_path(tmp_path):
    path = tmp_path / "application.properties"
    path.write_text("[ui]\ncolor_scheme = light\n")
    return path


@pytest.fixture
def session(monkeypatch):
    session = Mock()
    session.id = "s1"
    session.user_id = "7"
    monkeypatch.setattr(SessionFactory.instance(), "get_session", lambda _: session)
    return session


@pytest.fixture
def controller(session):
    return ClientController(Mock(), False, Mock())


@pytest.fixture
def systems():
    return [ProfileSystem("Home Server", "s1", "Ada")]


@pytest.fixture
def window(qtbot, themed_app, controller, systems, config_path):
    window = SettingsWindow(controller, lambda: systems, config_path)
    qtbot.addWidget(window)
    window.show()
    return window


def select_scheme(window, name):
    for row in range(window.scheme_list.count()):
        if window.scheme_list.item(row).data(QtCore.Qt.ItemDataRole.UserRole) == name:
            window.scheme_list.setCurrentRow(row)
            return
    raise AssertionError(name)


def test_settings_is_a_top_level_window_with_appearance_and_profile_pages(window):
    assert window.isWindow() and window.windowTitle() == "Settings"
    assert window.pages.currentIndex() == 0
    window.show_page("Profile")
    assert window.pages.currentIndex() == 1
    assert window.tab_buttons["Profile"].isChecked()
    window.show_page("Appearance")
    assert window.pages.currentIndex() == 0


def test_every_scheme_and_the_system_look_can_be_chosen(window):
    names = [window.scheme_list.item(row).data(QtCore.Qt.ItemDataRole.UserRole)
             for row in range(window.scheme_list.count())]
    assert names[0] == "system"
    assert {"light", "dark"} <= set(names)
    assert "System" in window.scheme_list.item(0).text()


def test_choosing_a_scheme_applies_it_and_saves_it_to_the_config(window, themed_app, config_path):
    select_scheme(window, "dark")
    assert themed_app.property("activeColorScheme") == "dark"
    assert read_active_theme(config_path) == "dark"
    assert window.appearance_status.text() == "Color scheme saved."
    select_scheme(window, "system")
    assert themed_app.property("activeColorScheme") == "system"
    assert read_active_theme(config_path) == "system"


def test_the_active_scheme_is_preselected_when_shown(window, themed_app):
    select_scheme(window, "dark")
    window.hide()
    themed_app.setProperty("activeColorScheme", "light")
    window.show()
    assert window.scheme_list.currentItem().data(QtCore.Qt.ItemDataRole.UserRole) == "light"


def test_a_scheme_that_cannot_be_applied_is_reported(window, monkeypatch):
    monkeypatch.setattr("view.dialog.settings_window.apply_color_scheme", Mock(side_effect=ValueError("bad")))
    select_scheme(window, "dark")
    assert "Unable to apply dark: bad" == window.appearance_status.text()


def test_a_scheme_that_cannot_be_saved_is_reported_but_stays_applied(window, themed_app, config_path):
    config_path.unlink()
    select_scheme(window, "dark")
    assert themed_app.property("activeColorScheme") == "dark"
    assert window.appearance_status.text().startswith("Applied, but it could not be saved")


def test_clearing_the_selection_does_nothing(window, themed_app):
    select_scheme(window, "dark")
    window.scheme_list.setCurrentRow(-1)
    assert themed_app.property("activeColorScheme") == "dark"


def test_profile_lists_systems_and_requests_the_current_avatar(window, controller):
    client_service = controller._ClientController__client_service
    assert window.system_combo.count() == 1
    assert window.system_combo.itemText(0) == "Home Server"
    client_service.request_user_avatars.assert_called_with("s1", ["7"])
    assert window.choose_avatar_button.isEnabled() and window.remove_avatar_button.isEnabled()
    assert window.profile_status.text() == ""


def test_profile_without_an_account_disables_changes(qtbot, themed_app, controller, session, config_path):
    session.user_id = None
    window = SettingsWindow(controller, lambda: [ProfileSystem("Local", "s1", "Admin")], config_path)
    qtbot.addWidget(window)
    window.show()
    assert not window.choose_avatar_button.isEnabled()
    assert not window.remove_avatar_button.isEnabled()
    assert "Sign in" in window.profile_status.text()


def test_profile_with_no_systems_is_inert(qtbot, themed_app, controller, config_path):
    window = SettingsWindow(controller, lambda: [], config_path)
    qtbot.addWidget(window)
    window.show()
    assert window.system_combo.count() == 0
    assert not window.choose_avatar_button.isEnabled()
    window.remove_avatar()
    controller._ClientController__client_service.request_set_user_avatar.assert_not_called()


def test_reloading_keeps_the_selected_system(window, systems):
    systems.append(ProfileSystem("Other", "s2", "Bob"))
    window.reload_profile_systems()
    window.system_combo.setCurrentIndex(1)
    window.reload_profile_systems()
    assert window.system_combo.currentData().session_id == "s2"


def test_choosing_an_image_sends_it_and_reports_the_result(window, controller, monkeypatch, tmp_path):
    image = QtGui.QImage(64, 64, QtGui.QImage.Format.Format_RGB32)
    image.fill(QtGui.QColor("green"))
    path = tmp_path / "me.png"
    image.save(str(path))
    monkeypatch.setattr(QtWidgets.QFileDialog, "getOpenFileName", lambda *args: (str(path), ""))
    window.choose_avatar_button.click()
    service = controller._ClientController__client_service
    sent = service.request_set_user_avatar.call_args.args
    assert sent[0] == "s1" and sent[1] == encode_avatar_image(image)
    assert window.profile_status.text() == "Saving avatar…"
    controller.avatar_update_succeeded.emit("s1")
    assert window.profile_status.text() == "Avatar saved."
    controller.avatar_update_failed.emit("s1", "too big")
    assert window.profile_status.text() == "Unable to save avatar: too big"


def test_updates_for_other_systems_are_ignored(window, controller):
    controller.avatar_update_succeeded.emit("other")
    controller.avatar_update_failed.emit("other", "x")
    assert window.profile_status.text() == ""


def test_cancelling_the_file_dialog_sends_nothing(window, controller, monkeypatch):
    monkeypatch.setattr(QtWidgets.QFileDialog, "getOpenFileName", lambda *args: ("", ""))
    window.choose_avatar_button.click()
    controller._ClientController__client_service.request_set_user_avatar.assert_not_called()


def test_an_unreadable_image_is_rejected_without_sending(window, controller, monkeypatch, tmp_path):
    path = tmp_path / "bad.png"
    path.write_bytes(b"nope")
    monkeypatch.setattr(QtWidgets.QFileDialog, "getOpenFileName", lambda *args: (str(path), ""))
    window.choose_avatar_button.click()
    assert "not a readable image" in window.profile_status.text()
    controller._ClientController__client_service.request_set_user_avatar.assert_not_called()


def test_removing_the_avatar_sends_an_empty_image(window, controller):
    window.remove_avatar_button.click()
    controller._ClientController__client_service.request_set_user_avatar.assert_called_once_with("s1", "")


def test_send_failures_are_shown(window, controller):
    controller._ClientController__client_service.request_set_user_avatar.side_effect = RuntimeError("offline")
    window.remove_avatar_button.click()
    assert window.profile_status.text() == "Unable to save avatar: offline"


def test_avatar_request_failures_do_not_break_the_page(qtbot, themed_app, controller, config_path):
    controller._ClientController__client_service.request_user_avatars.side_effect = RuntimeError("offline")
    window = SettingsWindow(controller, lambda: [ProfileSystem("Home", "s1", "Ada")], config_path)
    qtbot.addWidget(window)
    window.show()
    assert window.system_combo.count() == 1


def test_the_profile_picture_follows_the_model(window, controller):
    image = QtGui.QImage(64, 64, QtGui.QImage.Format.Format_RGB32)
    image.fill(QtGui.QColor("#ff0000"))
    controller.avatars_model.update("s1", {7: encode_avatar_image(image)})
    shown = window.avatar_label.pixmap().toImage()
    assert shown.pixelColor(48, 48) == QtGui.QColor("#ff0000")
