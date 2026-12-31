# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

"""PyQt theme editor and live SubSpace-style preview."""
import configparser
import logging

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import (QColorDialog, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
                             QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox,
                             QPushButton, QScrollArea, QSplitter, QStatusBar, QTableWidget,
                             QTableWidgetItem, QVBoxLayout, QWidget, QInputDialog)

from config import SYSTEM_COLOR_SCHEME
from theme_builder.workspace import ThemeDraft
from utils.about_dialog import add_about_menu
from utils.version import UI_VERSION
from utils.theme_files import COLOR_DESCRIPTIONS, COLOR_KEYS, normalize_color, validate_theme_name


logger = logging.getLogger(__name__)


def _contrast_color(value):
    color = QColor(value)
    luminance = (299 * color.red() + 587 * color.green() + 114 * color.blue()) / 1000
    return "#000000" if luminance > 150 else "#ffffff"


class ThemePreviewWidget(QWidget):
    """A sample client window styled with the draft's complete theme palette."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("previewRoot")
        self.setMinimumWidth(560)
        self.colors = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(9)

        header = QHBoxLayout()
        title = QLabel("SubSpace - Dashboard")
        title.setObjectName("previewTitle")
        title.setStyleSheet("font-weight: bold; font-size: 16px;")
        self.connection_status = QLabel("[ Connected ]")
        self.connection_status.setObjectName("connected")
        header.addWidget(title)
        header.addStretch(1)
        header.addWidget(self.connection_status)
        layout.addLayout(header)

        navigation = QHBoxLayout()
        for text, object_name in (("Welcome", "selected"), ("Messages", "normal"),
                                  ("Alerts*", "attention"), ("Chat*", "attentionSelected"),
                                  ("Admin", "disabled")):
            button = QPushButton(text)
            button.setObjectName(object_name)
            button.setEnabled(object_name != "disabled")
            navigation.addWidget(button)
        layout.addLayout(navigation)

        tabs = QHBoxLayout()
        for text, selected in (("Chat", True), ("Files", False), ("Users", False)):
            tab = QLabel(" " + text + " ")
            tab.setObjectName("sampleTabSelected" if selected else "sampleTab")
            tabs.addWidget(tab)
        tabs.addStretch(1)
        layout.addLayout(tabs)

        search_row = QHBoxLayout()
        search_row.addWidget(QLabel("Search:"))
        self.search_field = QLineEdit("status report")
        search_row.addWidget(self.search_field, 1)
        search_row.addWidget(QLabel("Disabled:"))
        disabled_field = QLineEdit("n/a")
        disabled_field.setEnabled(False)
        disabled_field.setMaximumWidth(95)
        search_row.addWidget(disabled_field)
        layout.addLayout(search_row)

        self.file_table = QTableWidget(4, 3)
        self.file_table.setHorizontalHeaderLabels(("Name", "Size", "Owner"))
        self.file_table.setAlternatingRowColors(True)
        self.file_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.file_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.file_table.verticalHeader().hide()
        self.file_table.horizontalHeader().setStretchLastSection(True)
        for row, values in enumerate((("report.txt", "4 KB", "admin"),
                                      ("notes.md", "12 KB", "pilot"),
                                      ("map.png", "1 MB", "pilot"),
                                      ("log.zip", "8 MB", "admin"))):
            for column, value in enumerate(values):
                self.file_table.setItem(row, column, QTableWidgetItem(value))
        self.file_table.setCurrentCell(1, 0)
        self.file_table.selectRow(1)
        self.file_table.setMaximumHeight(150)
        layout.addWidget(self.file_table)

        links = QHBoxLayout()
        help_link = QLabel('<a href="https://subspace.local/help">Docs: subspace.local/help</a>')
        help_link.setObjectName("helpLink")
        visited_link = QLabel('<a href="https://subspace.local/faq">Visited: subspace.local/faq</a>')
        visited_link.setObjectName("visitedLink")
        for link in (help_link, visited_link):
            link.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
            link.setOpenExternalLinks(False)
            links.addWidget(link)
        links.addStretch(1)
        layout.addLayout(links)

        self.warning = QLabel("! Server offline - retrying")
        self.warning.setObjectName("warning")
        layout.addWidget(self.warning)

        sample_details = QGridLayout()
        sample_details.setColumnStretch(1, 1)
        tooltip_frame = QFrame()
        tooltip_frame.setObjectName("tooltipCard")
        tooltip_layout = QVBoxLayout(tooltip_frame)
        tooltip_layout.setContentsMargins(10, 7, 10, 7)
        tooltip_title = QLabel("Tooltip preview")
        tooltip_title.setStyleSheet("font-weight: bold;")
        tooltip_text = QLabel("Click a contact to open a chat.")
        tooltip_layout.addWidget(tooltip_title)
        tooltip_layout.addWidget(tooltip_text)
        sample_details.addWidget(tooltip_frame, 0, 0, 2, 1)

        bevel = QFrame()
        bevel.setObjectName("bevelPanel")
        bevel.setFrameShape(QFrame.Shape.Panel)
        bevel.setFrameShadow(QFrame.Shadow.Raised)
        bevel_layout = QVBoxLayout(bevel)
        bevel_layout.setContentsMargins(12, 8, 12, 8)
        bevel_title = QLabel("3D bevel panel")
        bevel_title.setObjectName("bevelTitle")
        bevel_body = QLabel("light / midlight / dark / shadow")
        bevel_layout.addWidget(bevel_title)
        bevel_layout.addWidget(bevel_body)
        sample_details.addWidget(bevel, 0, 1, 2, 1)
        layout.addLayout(sample_details)

        network_row = QHBoxLayout()
        network_row.addWidget(QLabel("Network log"))
        self.network_log = QListWidget()
        self.network_log.addItems(("<- GET  /system/status", "-> POST /chat/message"))
        self.network_log.setMaximumHeight(68)
        network_row.addWidget(self.network_log, 1)
        layout.addLayout(network_row)
        layout.addStretch(1)

    def set_theme(self, colors):
        self.colors = None if colors is None else dict(colors)
        if self.colors is None:
            self.setStyleSheet("")
            self.setEnabled(False)
            return
        self.setEnabled(True)
        colors = self.colors
        palette = QPalette()
        role_keys = {
            QPalette.ColorRole.Window: "window",
            QPalette.ColorRole.WindowText: "window_text",
            QPalette.ColorRole.Base: "base",
            QPalette.ColorRole.AlternateBase: "alternate_base",
            QPalette.ColorRole.Text: "text",
            QPalette.ColorRole.Button: "button",
            QPalette.ColorRole.ButtonText: "button_text",
            QPalette.ColorRole.Highlight: "highlight",
            QPalette.ColorRole.HighlightedText: "highlighted_text",
            QPalette.ColorRole.ToolTipBase: "tooltip_base",
            QPalette.ColorRole.ToolTipText: "tooltip_text",
            QPalette.ColorRole.Link: "link",
            QPalette.ColorRole.LinkVisited: "link_visited",
            QPalette.ColorRole.Light: "light",
            QPalette.ColorRole.Midlight: "midlight",
            QPalette.ColorRole.Mid: "mid",
            QPalette.ColorRole.Dark: "dark",
            QPalette.ColorRole.Shadow: "shadow",
            QPalette.ColorRole.BrightText: "bright_text",
        }
        for role, key in role_keys.items():
            palette.setColor(QPalette.ColorGroup.Active, role, QColor(colors[key]))
            palette.setColor(QPalette.ColorGroup.Inactive, role, QColor(colors[key]))
        for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText,
                     QPalette.ColorRole.HighlightedText, QPalette.ColorRole.Link):
            palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(colors["disabled_text"]))
        palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Base, QColor(colors["window"]))
        palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Button, QColor(colors["button"]))
        palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Highlight, QColor(colors["mid"]))
        self.setPalette(palette)

        css = """
            QWidget#previewRoot { background-color: %(window)s; color: %(window_text)s; }
            QLineEdit, QTableWidget, QListWidget {
                background-color: %(base)s; color: %(text)s;
                selection-background-color: %(highlight)s;
                selection-color: %(highlighted_text)s;
                border: 1px solid %(mid)s;
            }
            QLineEdit:disabled { color: %(disabled_text)s; }
            QTableWidget { alternate-background-color: %(alternate_base)s; gridline-color: %(mid)s; }
            QHeaderView::section { background-color: %(button)s; color: %(button_text)s;
                                   border: 1px solid %(mid)s; padding: 3px; }
            QPushButton { background-color: %(button)s; color: %(button_text)s;
                          border: 1px solid %(mid)s; padding: 5px 9px; }
            QPushButton#selected { background-color: %(highlight)s; color: %(highlighted_text)s; }
            QPushButton#attention { color: %(attention)s; }
            QPushButton#attentionSelected { background-color: %(highlight)s;
                                            color: %(attention_selected)s; }
            QPushButton:disabled { color: %(disabled_text)s; }
            QLabel#connected, QLabel#outgoing { color: %(outgoing)s; }
            QLabel#warning { color: %(bright_text)s; font-weight: bold; }
            QLabel#helpLink, QLabel#helpLink a { color: %(link)s; }
            QLabel#visitedLink, QLabel#visitedLink a { color: %(link_visited)s; }
            QLabel#sampleTab { background-color: %(button)s; color: %(button_text)s;
                               border: 1px solid %(mid)s; padding: 3px; }
            QLabel#sampleTabSelected { background-color: %(highlight)s;
                                       color: %(highlighted_text)s; padding: 3px; }
            QFrame#tooltipCard { background-color: %(tooltip_base)s;
                                 color: %(tooltip_text)s; border: 1px solid %(mid)s; }
            QFrame#tooltipCard QLabel { color: %(tooltip_text)s; }
            QFrame#bevelPanel { background-color: %(midlight)s;
                                border-top: 3px solid %(light)s;
                                border-left: 3px solid %(light)s;
                                border-right: 3px solid %(dark)s;
                                border-bottom: 3px solid %(shadow)s; }
            QFrame#bevelPanel QLabel { background-color: %(button)s; color: %(button_text)s; }
        """ % colors
        self.setStyleSheet(css)
        self.network_log.item(0).setForeground(QColor(colors["attention"]))
        self.network_log.item(1).setForeground(QColor(colors["outgoing"]))


class ThemeBuilderWindow(QMainWindow):
    """Edit a theme draft, save or activate it, and preview changes immediately."""

    def __init__(self, workspace, parent=None):
        super().__init__(parent)
        self.workspace = workspace
        self.themes = []
        self.draft = None
        self.current_name = None
        self.active_name = None
        self.setWindowTitle("SubSpace Theme Builder")
        self.resize(1240, 820)
        self._build_ui()
        self._refresh_theme_list()
        logger.info("Theme builder window opened.")

    def _build_ui(self):
        container = QWidget()
        root = QVBoxLayout(container)
        actions = QHBoxLayout()
        self.new_button = QPushButton("New")
        self.save_button = QPushButton("Save")
        self.save_as_button = QPushButton("Save As…")
        self.activate_button = QPushButton("Activate")
        self.system_theme_button = QPushButton("Use System Theme")
        self.system_theme_button.setToolTip("Use the operating system's look, colors and light/dark appearance.")
        self.reload_button = QPushButton("Reload")
        for button in (self.new_button, self.save_button, self.save_as_button,
                       self.activate_button, self.system_theme_button, self.reload_button):
            actions.addWidget(button)
        actions.addStretch(1)
        root.addLayout(actions)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        editor = QWidget()
        editor_layout = QVBoxLayout(editor)
        editor_layout.addWidget(QLabel("Theme"))
        self.theme_combo = QComboBox()
        self.theme_combo.setObjectName("themeSelector")
        editor_layout.addWidget(self.theme_combo)
        self.active_label = QLabel()
        editor_layout.addWidget(self.active_label)
        editor_layout.addWidget(QLabel("Theme colors"))
        self.color_list = QListWidget()
        self.color_list.setObjectName("colorList")
        editor_layout.addWidget(self.color_list, 1)
        self.color_description = QLabel()
        self.color_description.setWordWrap(True)
        editor_layout.addWidget(self.color_description)

        color_editor = QHBoxLayout()
        self.color_swatch = QLabel()
        self.color_swatch.setFixedSize(34, 28)
        self.color_swatch.setFrameShape(QFrame.Shape.Box)
        self.color_edit = QLineEdit()
        self.color_edit.setObjectName("colorHex")
        self.color_edit.setMaxLength(7)
        self.color_edit.setMaximumWidth(100)
        self.choose_color_button = QPushButton("Pick…")
        self.reset_color_button = QPushButton("Undo color")
        color_editor.addWidget(self.color_swatch)
        color_editor.addWidget(self.color_edit)
        color_editor.addWidget(self.choose_color_button)
        editor_layout.addLayout(color_editor)
        editor_layout.addWidget(self.reset_color_button)

        preview_panel = QWidget()
        preview_layout = QVBoxLayout(preview_panel)
        preview_layout.addWidget(QLabel("Live example"))
        self.preview = ThemePreviewWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.preview)
        preview_layout.addWidget(scroll, 1)
        splitter.addWidget(editor)
        splitter.addWidget(preview_panel)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 2)
        splitter.setSizes((360, 760))
        root.addWidget(splitter, 1)
        self.setCentralWidget(container)
        self.setStatusBar(QStatusBar())
        self.about_action = add_about_menu(self, "SubSpace Theme Builder", UI_VERSION,
                                           "Builds, edits and installs SubSpace client color themes.")

        self.theme_combo.currentIndexChanged.connect(self._theme_selection_changed)
        self.color_list.currentRowChanged.connect(self._color_selection_changed)
        self.color_edit.editingFinished.connect(self._apply_typed_color)
        self.choose_color_button.clicked.connect(self._choose_color)
        self.reset_color_button.clicked.connect(self._reset_color)
        self.new_button.clicked.connect(lambda: self.create_theme())
        self.save_button.clicked.connect(lambda: self.save_theme())
        self.save_as_button.clicked.connect(lambda: self.save_theme_as())
        self.activate_button.clicked.connect(lambda: self.activate_theme())
        self.system_theme_button.clicked.connect(lambda: self.use_system_theme())
        self.reload_button.clicked.connect(self.reload_themes)

    def _refresh_theme_list(self, select_name=None):
        try:
            self.themes = self.workspace.themes()
            self.active_name = self.workspace.active_theme()
        except (OSError, ValueError, configparser.Error) as error:
            self.themes = []
            self.active_name = None
            self._show_message("Could not load themes: {}".format(error))
            logger.warning("Could not load theme list (%s).", type(error).__name__)

        active = self.active_name or "not set"
        if self.active_name == SYSTEM_COLOR_SCHEME:
            active += " (follows the operating system)"
        self.active_label.setText("Active theme: {}".format(active))
        self.system_theme_button.setEnabled(self.active_name != SYSTEM_COLOR_SCHEME)
        self.theme_combo.blockSignals(True)
        self.theme_combo.clear()
        for theme in self.themes:
            labels = []
            if theme.name == self.active_name:
                labels.append("active")
            if theme.built_in:
                labels.append("built-in")
            label = theme.name + (" ({})".format(", ".join(labels)) if labels else "")
            self.theme_combo.addItem(label, theme.name)
        if not self.themes:
            self.theme_combo.addItem("(No themes found)", None)
        index = self.theme_combo.findData(select_name) if select_name else -1
        self.theme_combo.setCurrentIndex(index if index >= 0 else (0 if self.themes else -1))
        self.theme_combo.blockSignals(False)
        name = self.theme_combo.currentData()
        if name:
            self._load_theme(name)
        else:
            self.current_name = None
            self.draft = None
            self._show_draft()
            self._show_message("No valid theme selected.")

    def _theme_selection_changed(self, index):
        name = self.theme_combo.itemData(index)
        if name is None or name == self.current_name:
            return
        if self.draft is not None and self.draft.dirty and not self._confirm_discard():
            self.theme_combo.blockSignals(True)
            previous = self.theme_combo.findData(self.current_name)
            self.theme_combo.setCurrentIndex(previous)
            self.theme_combo.blockSignals(False)
            return
        self._load_theme(name)

    def _load_theme(self, name):
        try:
            colors = self.workspace.load(name)
        except (OSError, ValueError, KeyError, configparser.Error) as error:
            self.current_name = name
            self.draft = None
            self._show_draft()
            self._show_message("Cannot load {}: {}".format(name, error))
            logger.warning("Could not load theme %s (%s).", name, type(error).__name__)
            return
        self.current_name = name
        self.draft = ThemeDraft(name, colors)
        self._show_draft()
        self._show_message("Loaded {}.".format(name))

    def _show_draft(self):
        self.color_list.blockSignals(True)
        self.color_list.clear()
        if self.draft is not None:
            for key in COLOR_KEYS:
                color = self.draft.colors[key]
                item = QListWidgetItem("{}    {}".format(key, color))
                item.setData(Qt.ItemDataRole.UserRole, key)
                item.setBackground(QColor(color))
                item.setForeground(QColor(_contrast_color(color)))
                self.color_list.addItem(item)
            self.color_list.setCurrentRow(self.draft.selected)
            key = self.draft.selected_key
            color = self.draft.colors[key]
            self.color_description.setText(COLOR_DESCRIPTIONS[key])
            self.color_edit.setText(color)
            self.color_swatch.setStyleSheet("background-color: {};".format(color))
        else:
            self.color_description.clear()
            self.color_edit.clear()
            self.color_swatch.setStyleSheet("")
        self.color_list.blockSignals(False)
        self.preview.set_theme(None if self.draft is None else self.draft.colors)
        enabled = self.draft is not None
        for button in (self.save_button, self.save_as_button, self.activate_button,
                       self.color_list, self.color_edit, self.choose_color_button,
                       self.reset_color_button):
            button.setEnabled(enabled)
        self.save_button.setText("Save" if self.draft is None or not self.draft.dirty else "Save*")

    def _color_selection_changed(self, row):
        if self.draft is None or not 0 <= row < len(COLOR_KEYS):
            return
        self.draft.selected = row
        key = self.draft.selected_key
        color = self.draft.colors[key]
        self.color_description.setText(COLOR_DESCRIPTIONS[key])
        self.color_edit.setText(color)
        self.color_swatch.setStyleSheet("background-color: {};".format(color))

    def _apply_typed_color(self):
        value = self.color_edit.text().strip()
        if value and not value.startswith("#"):
            value = "#" + value
        self._set_color(value)

    def _choose_color(self):
        if self.draft is None:
            return
        key = self.draft.selected_key
        selected = QColorDialog.getColor(QColor(self.draft.colors[key]), self,
                                         "Choose {}".format(key))
        if selected.isValid():
            self._set_color(selected.name())

    def _set_color(self, value):
        if self.draft is None:
            return
        try:
            self.draft.set_color(normalize_color(value))
        except ValueError:
            self.color_edit.setText(self.draft.colors[self.draft.selected_key])
            self._show_message("Invalid color: enter a value in #RRGGBB format.")
            return
        self._show_draft()
        self.color_list.setCurrentRow(self.draft.selected)
        self._show_message("Updated {}.".format(self.draft.selected_key))

    def _reset_color(self):
        if self.draft is None:
            return
        self.draft.revert_selected()
        self._show_draft()
        self._show_message("Restored {} to its last saved value.".format(self.draft.selected_key))

    def create_theme(self, name=None):
        if self.draft is None:
            self._show_message("Select a valid theme to use as a starting point.")
            return
        if self.draft.dirty and not self._confirm_discard():
            return
        if name is None:
            name, accepted = QInputDialog.getText(self, "New theme", "Theme name:")
            if not accepted:
                return
        try:
            name = validate_theme_name(name.strip())
        except (AttributeError, ValueError):
            self._show_message("Theme name must be a base filename using letters, digits, - or _.")
            return
        if name in self.workspace.names():
            self._show_message("{} already exists. Select it to edit.".format(name))
            return
        self.draft = ThemeDraft(name, self.draft.colors, saved=False)
        self.current_name = name
        self.theme_combo.blockSignals(True)
        self.theme_combo.addItem("{} (unsaved)".format(name), name)
        self.theme_combo.setCurrentIndex(self.theme_combo.count() - 1)
        self.theme_combo.blockSignals(False)
        self._show_draft()
        self._show_message("Created {} from the selected theme.".format(name))

    def save_theme(self, name=None, confirm_overwrite=True):
        if self.draft is None:
            return False
        if name is None:
            name = self.draft.name
        try:
            name = validate_theme_name(name)
        except ValueError:
            self._show_message("Theme name must be a base filename using letters, digits, - or _.")
            return False
        is_existing_target = name in self.workspace.names() and (
            name != self.draft.name or self.draft.saved_colors is None)
        if (is_existing_target and confirm_overwrite
                and QMessageBox.question(
                    self, "Overwrite theme",
                    "{} already exists. Overwrite it?".format(name),
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes):
            self._show_message("Save cancelled.")
            return False
        try:
            path = self.workspace.save(name, self.draft.colors)
        except (OSError, ValueError) as error:
            self._show_message("Could not save {}: {}".format(name, error))
            logger.warning("Could not save theme %s (%s).", name, type(error).__name__)
            return False
        self.draft.mark_saved(name)
        logger.info("Saved color theme %s to %s.", name, path)
        self._refresh_theme_list(select_name=name)
        self._show_message("Saved {} to {}.".format(name, path))
        return True

    def save_theme_as(self, name=None):
        if self.draft is None:
            return False
        if name is None:
            name, accepted = QInputDialog.getText(self, "Save theme as", "Theme name:",
                                                  text=self.draft.name)
            if not accepted:
                return False
        return self.save_theme(name.strip(), confirm_overwrite=True)

    def activate_theme(self):
        if self.draft is None:
            self._show_message("Select a valid theme to activate.")
            return False
        if self.draft.dirty and not self.save_theme():
            return False
        try:
            self.workspace.activate(self.draft.name)
        except (OSError, ValueError, configparser.Error) as error:
            self._show_message("Could not activate {}: {}".format(self.draft.name, error))
            logger.warning("Could not activate theme %s (%s).",
                           self.draft.name, type(error).__name__)
            return False
        self.active_name = self.draft.name
        logger.info("Activated color theme %s.", self.active_name)
        self._refresh_theme_list(select_name=self.active_name)
        self._show_message(
            "{} is now active. Restart SubSpace-client to apply it.".format(self.active_name))
        return True

    def use_system_theme(self):
        try:
            self.workspace.activate(SYSTEM_COLOR_SCHEME)
        except (OSError, ValueError, configparser.Error) as error:
            self._show_message("Could not use the system theme: {}".format(error))
            logger.warning("Could not activate the system theme (%s).", type(error).__name__)
            return False
        logger.info("Activated the system color theme.")
        self._refresh_theme_list(select_name=self.current_name)
        self._show_message("The system theme is now active. Restart SubSpace-client to apply it.")
        return True

    def reload_themes(self):
        if self.draft is not None and self.draft.dirty and not self._confirm_discard():
            return
        name = self.current_name
        self._refresh_theme_list(select_name=name)
        self._show_message("Reloaded themes.")

    def _confirm_discard(self):
        result = QMessageBox.question(
            self, "Discard changes",
            "Discard unsaved changes to {}?".format(self.draft.name),
            QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Cancel)
        return result == QMessageBox.StandardButton.Discard

    def _show_message(self, message):
        self.statusBar().showMessage(message)

    def closeEvent(self, event):
        if self.draft is not None and self.draft.dirty and not self._confirm_discard():
            event.ignore()
            return
        logger.info("Theme builder window closed.")
        event.accept()


def run(workspace):
    from PyQt6.QtWidgets import QApplication
    import sys

    application = QApplication.instance() or QApplication(sys.argv[:1])
    application.setApplicationName("SubSpace Theme Builder")
    window = ThemeBuilderWindow(workspace)
    window.show()
    return application.exec()
