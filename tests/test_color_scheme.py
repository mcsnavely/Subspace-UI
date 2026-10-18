from configparser import NoOptionError

import pytest
from PyQt5 import QtCore, QtGui, QtWidgets

from utils.color_scheme import PALETTE_ROLES, SCHEME_DIRECTORY, apply_color_scheme, load_color_scheme
from view.custom_ui_components.custom_ui_controls.button_bar import ButtonBar


@pytest.fixture
def themed_app(qapp):
    style = qapp.style().objectName()
    palette = QtGui.QPalette(qapp.palette())
    stylesheet = qapp.styleSheet()
    yield qapp
    qapp.setStyle(style)
    qapp.setPalette(palette)
    qapp.setStyleSheet(stylesheet)


@pytest.mark.parametrize("name", ["brown", "dark", "light", "colorful", "aurora"])
def test_schemes_apply_application_wide_and_preserve_status_colors(themed_app, qtbot, name):
    colors = load_color_scheme(name)
    apply_color_scheme(themed_app, name)
    palette = themed_app.palette()
    for key, role in PALETTE_ROLES.items():
        assert palette.color(QtGui.QPalette.Active, role) == colors[key]
        assert palette.color(QtGui.QPalette.Inactive, role) == colors[key]
    assert palette.color(QtGui.QPalette.Disabled, QtGui.QPalette.Text) == colors["disabled_text"]

    dialog = QtWidgets.QDialog()
    qtbot.addWidget(dialog)
    editor = QtWidgets.QLineEdit(dialog)
    assert editor.palette().color(QtGui.QPalette.Base) == colors["base"]
    table = QtWidgets.QTableWidget(1, 1, dialog)
    item = QtWidgets.QTableWidgetItem("Unsaved edit")
    item.setForeground(QtCore.Qt.yellow)
    table.setItem(0, 0, item)
    assert item.foreground().color() == QtGui.QColor("yellow")
    item.setForeground(QtGui.QBrush())
    assert table.palette().color(QtGui.QPalette.Text) == colors["text"]

    bar = ButtonBar(True, "Welcome", "Notifications")
    qtbot.addWidget(bar)
    button = bar.get_button("Notifications")
    assert button.palette().color(QtGui.QPalette.Button) == colors["button"]
    bar.highlight_button("Notifications")
    bar.set_notification_unread(True)
    button.ensurePolished()
    assert button.palette().color(QtGui.QPalette.Button) == colors["highlight"]
    assert button.palette().color(QtGui.QPalette.ButtonText) == QtGui.QColor("yellow")
    bar.set_notification_unread(False)
    button.ensurePolished()
    assert button.palette().color(QtGui.QPalette.ButtonText) == colors["highlighted_text"]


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
