# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from configparser import NoOptionError

import pytest
from PyQt6 import QtCore, QtGui, QtWidgets

from utils.color_scheme import (
    PALETTE_ROLES, SCHEME_DIRECTORY, STATUS_COLORS, apply_color_scheme, dashboard_panel_color, load_color_scheme,
    status_color,
)
from view.custom_ui_components.custom_ui_controls.button_bar import ButtonBar
from tools.network_message_container import MessageWrapper
from view.custom_ui_components.network_messages.network_message_viewer import MessageListItem
from view.custom_ui_components.main_control_bar import UiMainWindow


BUNDLED_SCHEMES = ["aurora", "brown", "colorful", "cyberpunk", "dark", "earthy", "light", "tokyo_night"]


@pytest.fixture
def themed_app(qapp):
    style = qapp.style().objectName()
    palette = QtGui.QPalette(qapp.palette())
    stylesheet = qapp.styleSheet()
    status_colors = qapp.property("statusColors")
    native_style = qapp.property("nativeStyle")
    yield qapp
    qapp.setProperty("nativeStyle", native_style)
    qapp.setStyle(style)
    qapp.setPalette(palette)
    qapp.setStyleSheet(stylesheet)
    qapp.setProperty("statusColors", status_colors)


@pytest.mark.parametrize("name", BUNDLED_SCHEMES)
def test_schemes_apply_application_wide_and_use_status_colors(themed_app, qtbot, name):
    colors = load_color_scheme(name)
    apply_color_scheme(themed_app, name)
    palette = themed_app.palette()
    for key, role in PALETTE_ROLES.items():
        assert palette.color(QtGui.QPalette.ColorGroup.Active, role) == colors[key]
        assert palette.color(QtGui.QPalette.ColorGroup.Inactive, role) == colors[key]
    assert palette.color(QtGui.QPalette.ColorGroup.Disabled, QtGui.QPalette.ColorRole.Text) == colors["disabled_text"]

    dialog = QtWidgets.QDialog()
    qtbot.addWidget(dialog)
    editor = QtWidgets.QLineEdit(dialog)
    assert editor.palette().color(QtGui.QPalette.ColorRole.Base) == colors["base"]
    table = QtWidgets.QTableWidget(1, 1, dialog)
    item = QtWidgets.QTableWidgetItem("Unsaved edit")
    item.setForeground(status_color("attention"))
    table.setItem(0, 0, item)
    assert item.foreground().color() == colors["attention"]
    item.setForeground(QtGui.QBrush())
    assert table.palette().color(QtGui.QPalette.ColorRole.Text) == colors["text"]

    bar = ButtonBar(True, "Welcome", "Notifications")
    qtbot.addWidget(bar)
    button = bar.get_button("Notifications")
    assert button.palette().color(QtGui.QPalette.ColorRole.Button) == colors["button"]
    bar.highlight_button("Notifications")
    bar.set_notification_unread(True)
    button.ensurePolished()
    assert button.palette().color(QtGui.QPalette.ColorRole.Button) == colors["highlight"]
    assert button.palette().color(QtGui.QPalette.ColorRole.ButtonText) == colors["attention_selected"]
    bar.highlight_button("Welcome")
    button.ensurePolished()
    assert button.palette().color(QtGui.QPalette.ColorRole.ButtonText) == colors["attention"]
    bar.highlight_button("Notifications")
    bar.set_notification_unread(False)
    button.ensurePolished()
    assert button.palette().color(QtGui.QPalette.ColorRole.ButtonText) == colors["highlighted_text"]
    incoming = MessageListItem(MessageWrapper("Server", '{"targetAction":"GET"}', True))
    outgoing = MessageListItem(MessageWrapper("Server", '{"targetAction":"GET"}', False))
    assert incoming.foreground().color() == colors["attention"]
    assert outgoing.foreground().color() == colors["outgoing"]
    assert incoming.foreground() != outgoing.foreground()
    assert incoming.is_incoming and outgoing.is_outgoing


@pytest.mark.parametrize("name", ["light", "dark", "aurora", "cyberpunk", "tokyo_night"])
def test_buttons_and_tabs_render_rounded_theme_surfaces(themed_app, qtbot, name):
    colors = load_color_scheme(name)
    apply_color_scheme(themed_app, name)
    window = QtWidgets.QWidget()
    qtbot.addWidget(window)
    layout = QtWidgets.QVBoxLayout(window)
    button = QtWidgets.QPushButton("Action")
    layout.addWidget(button)
    tabs = QtWidgets.QTabWidget()
    tabs.addTab(QtWidgets.QWidget(), "First page")
    tabs.addTab(QtWidgets.QWidget(), "Second page")
    layout.addWidget(tabs)
    window.resize(320, 160)
    window.show()

    image = window.grab().toImage().scaled(window.size())
    button_rect = button.geometry()
    assert image.pixelColor(button_rect.topLeft()) == colors["window"]
    assert image.pixelColor(button_rect.right() - 10, button_rect.center().y()) == colors["button"]

    bar = tabs.tabBar()
    qtbot.mouseClick(bar, QtCore.Qt.MouseButton.LeftButton, pos=bar.tabRect(1).center())
    assert tabs.currentIndex() == 1
    image = window.grab().toImage().scaled(window.size())
    for index, role in enumerate(("button", "highlight")):
        corner = bar.mapTo(window, bar.tabRect(index).topLeft())
        assert image.pixelColor(corner + QtCore.QPoint(1, 1)) == colors["window"]
        assert image.pixelColor(corner + QtCore.QPoint(8, 5)) == colors[role]


@pytest.mark.parametrize("name", ["../dark", "/tmp/dark", "dark.properties", "", "dark/light"])
def test_rejects_invalid_scheme_names(name):
    with pytest.raises(ValueError, match="base filename"):
        load_color_scheme(name)


def test_missing_scheme_raises_explicit_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="missing.properties"):
        load_color_scheme("missing", tmp_path)


def test_invalid_color_raises_explicit_error(tmp_path):
    text = (SCHEME_DIRECTORY / "dark.properties").read_text()
    (tmp_path / "invalid.properties").write_text(text.replace("#20252e", "not-a-color"))
    with pytest.raises(ValueError, match="Invalid color for window"):
        load_color_scheme("invalid", tmp_path)


def test_incomplete_scheme_raises_explicit_error(tmp_path):
    (tmp_path / "incomplete.properties").write_text("[colors]\nwindow = #ffffff\n")
    with pytest.raises(NoOptionError):
        load_color_scheme("incomplete", tmp_path)


def test_scheme_paths_do_not_depend_on_working_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert load_color_scheme("dark")["window"].name() == "#20252e"


@pytest.mark.parametrize("name", ["earthy", "aurora", "cyberpunk", "tokyo_night"])
@pytest.mark.parametrize("foreground,background", [
    ("window_text", "window"),
    ("text", "base"),
    ("text", "alternate_base"),
    ("button_text", "button"),
    ("highlighted_text", "highlight"),
    ("tooltip_text", "tooltip_base"),
    ("link", "base"),
    ("link_visited", "base"),
    ("disabled_text", "window"),
    ("disabled_text", "base"),
    ("disabled_text", "button"),
])
def test_scheme_text_contrast(name, foreground, background):
    colors = load_color_scheme(name)
    minimum = 3 if foreground == "disabled_text" else 4.5
    assert contrast_ratio(colors[foreground], colors[background]) >= minimum


def contrast_ratio(first, second):
    def luminance(color):
        channels = (color.redF(), color.greenF(), color.blueF())
        linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return sum(c * weight for c, weight in zip(linear, (0.2126, 0.7152, 0.0722)))

    lighter, darker = sorted((luminance(first), luminance(second)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


@pytest.mark.parametrize("name", ["aurora", "cyberpunk", "tokyo_night"])
@pytest.mark.parametrize("foreground,background,minimum", [
    ("mid", "base", 3),
    ("mid", "button", 3),
    ("mid", "admin_panel", 3),
    ("midlight", "alternate_base", 3),
    ("dark", "admin_panel", 3),
    ("highlight", "window", 3),
    ("highlight", "button", 2),
    ("highlighted_text", "highlight", 4.5),
    ("disabled_text", "button", 4.5),
    ("bright_text", "button", 4.5),
])
def test_controls_and_states_have_visible_contrast(name, foreground, background, minimum):
    colors = load_color_scheme(name, SCHEME_DIRECTORY)
    colors["admin_panel"] = dashboard_panel_color(colors["window"], "admin_panel")
    ratio = contrast_ratio(colors[foreground], colors[background])
    assert ratio >= minimum, f"{name}: {foreground} on {background}: {ratio:.2f}:1 (expected {minimum}:1)"


@pytest.mark.parametrize("name", BUNDLED_SCHEMES)
@pytest.mark.parametrize("foreground,background", [
    ("attention", "window"),
    ("attention", "base"),
    ("attention", "alternate_base"),
    ("attention", "button"),
    ("attention_selected", "highlight"),
    ("outgoing", "base"),
    ("outgoing", "alternate_base"),
])
def test_status_colors_are_readable_in_every_scheme(name, foreground, background):
    colors = load_color_scheme(name)
    assert contrast_ratio(colors[foreground], colors[background]) >= 4.5


def test_unknown_status_color_is_rejected():
    with pytest.raises(ValueError, match="Unknown status color"):
        status_color("unknown")


@pytest.mark.parametrize("name", BUNDLED_SCHEMES)
def test_dashboard_panels_have_distinct_readable_theme_shades(themed_app, qtbot, name):
    colors = load_color_scheme(name)
    apply_color_scheme(themed_app, name)
    shades = []
    for panel_name in ("main_panel", "notifications_panel", "client_panel", "admin_panel"):
        panel = UiMainWindow.create_panel("Panel", panel_name)
        qtbot.addWidget(panel)
        background = panel.palette().color(QtGui.QPalette.ColorRole.Window)
        shades.append(background.name())
        assert background != colors["window"]
        assert contrast_ratio(colors["window_text"], background) >= 4.5
        assert contrast_ratio(colors["attention"], background) >= 4.5
        assert panel.palette().color(QtGui.QPalette.ColorRole.Base) == colors["base"]
        child = QtWidgets.QWidget(panel)
        child.setGeometry(10, 30, 80, 40)
        panel.show()
        child.ensurePolished()
        image = child.grab().toImage()
        assert image.pixelColor(40, 20) == background
        editor = QtWidgets.QLineEdit(child)
        editor.ensurePolished()
        assert editor.palette().color(QtGui.QPalette.ColorRole.Base) == colors["base"]
    assert len(set(shades)) == 4


@pytest.mark.parametrize("name", BUNDLED_SCHEMES)
def test_dashboard_title_bars_are_darker_readable_and_scoped(themed_app, qtbot, name):
    colors = load_color_scheme(name)
    apply_color_scheme(themed_app, name)
    for panel_name in ("main_panel", "notifications_panel", "client_panel", "admin_panel"):
        window = QtWidgets.QWidget()
        qtbot.addWidget(window)
        panel = UiMainWindow.create_panel("Dashboard Title", panel_name)
        panel.setParent(window)
        panel.move(10, 10)
        content = QtWidgets.QLabel("Normal content", panel)
        panel.layout().addWidget(content)
        panel.resize(420, 180)
        window.resize(620, 200)
        window.show()
        panel.ensurePolished()
        title = panel.title_bar
        title.ensurePolished()
        background = panel.palette().color(QtGui.QPalette.ColorRole.Window)
        title_background = title.palette().color(QtGui.QPalette.ColorRole.Window)
        foreground = title.palette().color(QtGui.QPalette.ColorRole.WindowText)
        assert title_background.lightnessF() < background.lightnessF()
        assert contrast_ratio(foreground, title_background) >= 4.5
        assert title.font().weight() > content.font().weight()
        assert title.font().pointSize() == content.font().pointSize()
        assert panel.title() == title.text()
        assert title.width() == panel.width() - 2
        assert content.geometry().top() > title.geometry().bottom()
        image = window.grab().toImage().scaled(window.size())
        bounds = panel.geometry()
        assert image.pixelColor(bounds.topLeft()) == colors["window"]
        assert image.pixelColor(bounds.bottomRight()) == colors["window"]
        assert image.pixelColor(bounds.right() - 15, bounds.top() + title.height() // 2) == title_background
        assert image.pixelColor(bounds.right() - 15, bounds.bottom() - 15) == background
        assert image.pixelColor(bounds.center().x(), bounds.bottom()) == colors["mid"]
        panel.resize(600, 180)
        QtWidgets.QApplication.processEvents()
        assert title.width() == panel.width() - 2


def test_theme_file_keys_cover_every_client_color():
    from utils.color_scheme import STATUS_COLORS
    from utils.theme_files import COLOR_KEYS

    assert set(COLOR_KEYS) == {*PALETTE_ROLES, "disabled_text", *STATUS_COLORS}
    assert len(COLOR_KEYS) == len(set(COLOR_KEYS))


def test_installed_theme_overrides_bundled_theme_by_default(tmp_path, monkeypatch):
    from utils import theme_files

    text = (SCHEME_DIRECTORY / "dark.properties").read_text()
    (tmp_path / "dark.properties").write_text(text.replace("#20252e", "#010203"))
    (tmp_path / "custom.properties").write_text(text)
    monkeypatch.setattr(theme_files, "INSTALLED_THEME_DIRECTORY", tmp_path)
    assert load_color_scheme("dark")["window"].name() == "#010203"
    assert load_color_scheme("custom")["window"].name() == "#20252e"
    assert load_color_scheme("light") == load_color_scheme("light", SCHEME_DIRECTORY)


def os_palette(name):
    """Stands in for the palette the OS provides in light or dark mode."""
    colors = load_color_scheme(name)
    palette = QtGui.QPalette()
    for key, role in PALETTE_ROLES.items():
        palette.setColor(role, colors[key])
    return colors, palette


def test_system_scheme_hands_style_and_colors_back_to_the_operating_system(themed_app):
    apply_color_scheme(themed_app, "brown")
    native_style = themed_app.property("nativeStyle")

    apply_color_scheme(themed_app, "system")

    assert themed_app.style().name() == native_style
    assert themed_app.styleSheet() == ""
    brown = load_color_scheme("brown")
    for key in ("window", "window_text", "base", "text", "button", "highlight"):
        assert themed_app.palette().color(PALETTE_ROLES[key]) != brown[key]
    assert themed_app.property("statusColors") is None


@pytest.mark.parametrize("appearance", ["light", "dark"])
def test_system_status_colors_follow_the_operating_system_appearance(themed_app, appearance):
    apply_color_scheme(themed_app, "system")
    colors, palette = os_palette(appearance)

    themed_app.setPalette(palette)

    for role in STATUS_COLORS:
        assert status_color(role) == colors[role]


def test_dashboard_panels_and_unread_buttons_recolor_when_the_os_appearance_changes(themed_app, qtbot):
    apply_color_scheme(themed_app, "system")
    dashboard = QtWidgets.QWidget()
    qtbot.addWidget(dashboard)
    panel = UiMainWindow.create_panel("Panel", "client_panel")
    panel.setParent(dashboard)
    bar = ButtonBar(True, "Welcome", "Notifications")
    bar.setParent(dashboard)
    bar.set_notification_unread(True)

    for appearance in ("light", "dark"):
        colors, palette = os_palette(appearance)
        themed_app.setPalette(palette)
        background = dashboard_panel_color(colors["window"], "client_panel")
        assert panel.palette().color(QtGui.QPalette.ColorRole.Window) == background
        assert background.darker(115).name() in panel.title_bar.styleSheet()
        assert colors["window_text"].name() in panel.title_bar.styleSheet()
        assert background.name() in panel.styleSheet()
        assert colors["attention"].name() in bar.get_button("Notifications").styleSheet()


def test_palette_changes_that_keep_the_colors_do_not_restyle_panels_or_read_buttons(themed_app, qtbot, monkeypatch):
    apply_color_scheme(themed_app, "system")
    panel = UiMainWindow.create_panel("Panel", "client_panel")
    qtbot.addWidget(panel)
    bar = ButtonBar(True, "Welcome", "Notifications")
    qtbot.addWidget(bar)
    colors, palette = os_palette("dark")
    themed_app.setPalette(palette)
    restyled = []
    monkeypatch.setattr(panel, "setStyleSheet", restyled.append)
    monkeypatch.setattr(bar, "highlight_button", restyled.append)

    palette.setColor(QtGui.QPalette.ColorRole.Highlight, QtGui.QColor("#123456"))
    themed_app.setPalette(palette)

    assert restyled == []
