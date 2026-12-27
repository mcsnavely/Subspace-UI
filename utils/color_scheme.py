from PyQt6 import QtGui, QtWidgets

from utils.theme_files import BUNDLED_THEME_DIRECTORY, find_theme, read_theme


SCHEME_DIRECTORY = BUNDLED_THEME_DIRECTORY
STATUS_COLORS = ("attention", "attention_selected", "outgoing")
PALETTE_ROLES = {
    "window": QtGui.QPalette.ColorRole.Window,
    "window_text": QtGui.QPalette.ColorRole.WindowText,
    "base": QtGui.QPalette.ColorRole.Base,
    "alternate_base": QtGui.QPalette.ColorRole.AlternateBase,
    "text": QtGui.QPalette.ColorRole.Text,
    "button": QtGui.QPalette.ColorRole.Button,
    "button_text": QtGui.QPalette.ColorRole.ButtonText,
    "highlight": QtGui.QPalette.ColorRole.Highlight,
    "highlighted_text": QtGui.QPalette.ColorRole.HighlightedText,
    "tooltip_base": QtGui.QPalette.ColorRole.ToolTipBase,
    "tooltip_text": QtGui.QPalette.ColorRole.ToolTipText,
    "link": QtGui.QPalette.ColorRole.Link,
    "link_visited": QtGui.QPalette.ColorRole.LinkVisited,
    "light": QtGui.QPalette.ColorRole.Light,
    "midlight": QtGui.QPalette.ColorRole.Midlight,
    "mid": QtGui.QPalette.ColorRole.Mid,
    "dark": QtGui.QPalette.ColorRole.Dark,
    "shadow": QtGui.QPalette.ColorRole.Shadow,
    "bright_text": QtGui.QPalette.ColorRole.BrightText,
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
    for role in (QtGui.QPalette.ColorRole.WindowText, QtGui.QPalette.ColorRole.Text, QtGui.QPalette.ColorRole.ButtonText,
                 QtGui.QPalette.ColorRole.HighlightedText):
        palette.setColor(QtGui.QPalette.ColorGroup.Disabled, role, colors["disabled_text"])
    palette.setColor(QtGui.QPalette.ColorGroup.Disabled, QtGui.QPalette.ColorRole.Highlight, colors["mid"])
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
