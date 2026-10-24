from configparser import ConfigParser
from pathlib import Path
import re

from PyQt5 import QtGui, QtWidgets


SCHEME_DIRECTORY = Path(__file__).resolve().parent.parent / "color_scheme"
STATUS_COLORS = ("attention", "attention_selected", "outgoing")
PALETTE_ROLES = {
    "window": QtGui.QPalette.Window,
    "window_text": QtGui.QPalette.WindowText,
    "base": QtGui.QPalette.Base,
    "alternate_base": QtGui.QPalette.AlternateBase,
    "text": QtGui.QPalette.Text,
    "button": QtGui.QPalette.Button,
    "button_text": QtGui.QPalette.ButtonText,
    "highlight": QtGui.QPalette.Highlight,
    "highlighted_text": QtGui.QPalette.HighlightedText,
    "tooltip_base": QtGui.QPalette.ToolTipBase,
    "tooltip_text": QtGui.QPalette.ToolTipText,
    "link": QtGui.QPalette.Link,
    "link_visited": QtGui.QPalette.LinkVisited,
    "light": QtGui.QPalette.Light,
    "midlight": QtGui.QPalette.Midlight,
    "mid": QtGui.QPalette.Mid,
    "dark": QtGui.QPalette.Dark,
    "shadow": QtGui.QPalette.Shadow,
    "bright_text": QtGui.QPalette.BrightText,
}


def load_color_scheme(name, directory=SCHEME_DIRECTORY):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        raise ValueError("Color scheme must be a base filename, such as brown or dark")
    path = Path(directory) / (name + ".properties")
    parser = ConfigParser(interpolation=None)
    if not parser.read(path, encoding="utf-8"):
        raise FileNotFoundError("Color scheme file not found: {}".format(path))
    colors = {}
    for key in (*PALETTE_ROLES, "disabled_text", *STATUS_COLORS):
        value = parser.get("colors", key)
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
            raise ValueError("Invalid color for {} in {}: expected #RRGGBB".format(key, path))
        colors[key] = QtGui.QColor(value)
    return colors


def status_color(role):
    if role not in STATUS_COLORS:
        raise ValueError("Unknown status color: {}".format(role))
    app = QtWidgets.QApplication.instance()
    colors = app.property("statusColors") if app is not None else None
    if colors is None:
        colors = load_color_scheme("light")
    return QtGui.QColor(colors[role])


def dashboard_panel_color(background, name):
    amount = {
        "main_panel": 0.02,
        "notifications_panel": 0.04,
        "client_panel": 0.06,
        "admin_panel": 0.08,
    }[name]
    target = 0 if background.lightnessF() > 0.5 else 255
    return QtGui.QColor(*(round(channel + (target - channel) * amount)
                          for channel in (background.red(), background.green(), background.blue())))


def apply_color_scheme(app: QtWidgets.QApplication, name: str):
    colors = load_color_scheme(name)
    app.setProperty("statusColors", {key: colors[key] for key in STATUS_COLORS})
    app.setStyle("Fusion")
    palette = QtGui.QPalette()
    for key, role in PALETTE_ROLES.items():
        palette.setColor(role, colors[key])
    for role in (QtGui.QPalette.WindowText, QtGui.QPalette.Text, QtGui.QPalette.ButtonText,
                 QtGui.QPalette.HighlightedText):
        palette.setColor(QtGui.QPalette.Disabled, role, colors["disabled_text"])
    palette.setColor(QtGui.QPalette.Disabled, QtGui.QPalette.Highlight, colors["mid"])
    app.setPalette(palette)
    app.setStyleSheet("""
        QToolTip {
            color: palette(tool-tip-text);
            background-color: palette(tool-tip-base);
            border: 1px solid palette(mid);
            padding: 4px;
        }
        QTabBar::tab {
            background: palette(button);
            color: palette(button-text);
            border: 1px solid palette(mid);
            padding: 6px 10px;
        }
        QTabBar::tab:selected {
            background: palette(highlight);
            color: palette(highlighted-text);
        }
        QTabBar::tab:disabled { color: palette(mid); }
        QHeaderView::section {
            background: palette(button);
            color: palette(button-text);
            border: 1px solid palette(mid);
            padding: 4px;
        }
    """)
