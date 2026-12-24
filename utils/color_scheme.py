from PyQt5 import QtGui, QtWidgets

from utils.theme_files import BUNDLED_THEME_DIRECTORY, find_theme, read_theme


SCHEME_DIRECTORY = BUNDLED_THEME_DIRECTORY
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


def load_color_scheme(name, directory=None):
    """Load a theme; by default installed themes override bundled ones of the same name."""
    path = find_theme(name, None if directory is None else (directory,))
    return {key: QtGui.QColor(value) for key, value in read_theme(path).items()}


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
        QPushButton, QToolButton {
            background: palette(button);
            color: palette(button-text);
            border: 1px solid palette(mid);
            border-radius: 7px;
        }
        QPushButton { padding: 4px 10px; }
        QToolButton { padding: 3px; }
        QPushButton:default, QPushButton:hover, QToolButton:hover {
            border-color: palette(highlight);
        }
        QPushButton:pressed, QToolButton:pressed { background: palette(alternate-base); }
        QPushButton:focus, QToolButton:focus { border-color: palette(button-text); }
        QPushButton:disabled, QToolButton:disabled {
            color: %(disabled_text)s;
            border-color: palette(mid);
        }
        QTabWidget::pane {
            border: 1px solid palette(mid);
            border-radius: 8px;
        }
        QTabBar::tab {
            background: palette(button);
            color: palette(button-text);
            border: 1px solid palette(mid);
            border-radius: 8px;
            margin: 1px;
            padding: 4px 9px;
        }
        QTabBar::tab:hover:enabled { border-color: palette(highlight); }
        QTabBar::tab:selected {
            background: palette(highlight);
            color: palette(highlighted-text);
            border-color: palette(highlight);
        }
        QTabBar::tab:selected:focus { border-color: palette(highlighted-text); }
        QTabBar::tab:disabled {
            background: palette(button);
            color: %(disabled_text)s;
            border-color: palette(mid);
        }
        QHeaderView::section {
            background: palette(button);
            color: palette(button-text);
            border: 1px solid palette(mid);
            padding: 4px;
        }
    """ % {"disabled_text": colors["disabled_text"].name()})
