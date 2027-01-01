# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import logging
from typing import Callable, NamedTuple

from PyQt6 import QtCore, QtGui, QtWidgets

from config import DEFAULT_CONFIG_PATH, SYSTEM_COLOR_SCHEME
from controller.client_controller import ClientController
from controller.services.session.session_factory import SessionFactory
from utils.avatar import AvatarError, avatar_pixmap, encode_avatar_file
from utils.color_scheme import apply_color_scheme, load_color_scheme
from utils.theme_files import list_themes, read_active_theme, set_active_theme

logger = logging.getLogger(__name__)

SYSTEM_SCHEME_LABEL = "System (follows macOS light / dark)"
PROFILE_AVATAR_SIZE = 96


class ProfileSystem(NamedTuple):
    """A connected system whose avatar the user can change."""
    label: str
    session_id: str
    display_name: str


def _theme_icon(name: str) -> QtGui.QIcon:
    pixmap = QtGui.QPixmap(28, 28)
    pixmap.fill(QtCore.Qt.GlobalColor.transparent)
    painter = QtGui.QPainter(pixmap)
    painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    if name == SYSTEM_COLOR_SCHEME:
        painter.setBrush(QtGui.QColor("#f5f5f7"))
        painter.drawPie(2, 2, 24, 24, 90 * 16, 180 * 16)
        painter.setBrush(QtGui.QColor("#1e1e1e"))
        painter.drawPie(2, 2, 24, 24, 270 * 16, 180 * 16)
    else:
        try:
            colors = load_color_scheme(name)
            painter.setBrush(colors["window"])
            painter.drawEllipse(2, 2, 24, 24)
            painter.setBrush(colors["highlight"])
            painter.drawPie(6, 6, 16, 16, 0, 180 * 16)
        except (OSError, ValueError, KeyError):
            logger.warning("Unable to preview color scheme %s", name)
    painter.end()
    return QtGui.QIcon(pixmap)


class SettingsWindow(QtWidgets.QWidget):
    """The normal Settings window (Cmd+,): appearance and the user's profile avatar."""

    def __init__(self, client_controller: ClientController,
                 systems_provider: Callable[[], list[ProfileSystem]],
                 config_path=DEFAULT_CONFIG_PATH, parent=None):
        super().__init__(parent, QtCore.Qt.WindowType.Window)
        self.__controller = client_controller
        self.__systems_provider = systems_provider
        self.__config_path = config_path
        self.setObjectName("settings_window")
        self.setWindowTitle("Settings")
        self.resize(520, 420)

        layout = QtWidgets.QVBoxLayout(self)
        toolbar = QtWidgets.QHBoxLayout()
        toolbar.addStretch()
        self.pages = QtWidgets.QStackedWidget(self)
        self.tab_buttons = {}
        group = QtWidgets.QButtonGroup(self)
        for index, title in enumerate(("Appearance", "Profile")):
            button = QtWidgets.QToolButton(self)
            button.setText(title)
            button.setCheckable(True)
            button.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextOnly)
            button.setObjectName("settings_tab_" + title.lower())
            button.clicked.connect(lambda _checked, page=index: self.pages.setCurrentIndex(page))
            group.addButton(button)
            toolbar.addWidget(button)
            self.tab_buttons[title] = button
        toolbar.addStretch()
        layout.addLayout(toolbar)
        layout.addWidget(self.pages, 1)
        self.tab_buttons["Appearance"].setChecked(True)

        self.__build_appearance_page()
        self.__build_profile_page()
        self.__controller.avatars_model.avatars_changed.connect(self.__refresh_avatar)
        self.__controller.avatar_update_succeeded.connect(self.__avatar_saved)
        self.__controller.avatar_update_failed.connect(self.__avatar_failed)

    def showEvent(self, event):
        super().showEvent(event)
        self.reload_profile_systems()
        self.__select_active_scheme()

    def show_page(self, title: str) -> None:
        self.tab_buttons[title].click()

    def __build_appearance_page(self) -> None:
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        layout.addWidget(QtWidgets.QLabel("Color scheme"))
        self.scheme_list = QtWidgets.QListWidget(page)
        self.scheme_list.setObjectName("scheme_list")
        self.scheme_list.setIconSize(QtCore.QSize(28, 28))
        system_item = QtWidgets.QListWidgetItem(_theme_icon(SYSTEM_COLOR_SCHEME), SYSTEM_SCHEME_LABEL)
        system_item.setData(QtCore.Qt.ItemDataRole.UserRole, SYSTEM_COLOR_SCHEME)
        self.scheme_list.addItem(system_item)
        for theme in list_themes():
            item = QtWidgets.QListWidgetItem(_theme_icon(theme.name), theme.name.replace("_", " ").title())
            item.setData(QtCore.Qt.ItemDataRole.UserRole, theme.name)
            self.scheme_list.addItem(item)
        self.scheme_list.currentItemChanged.connect(self.__scheme_chosen)
        layout.addWidget(self.scheme_list, 1)
        self.appearance_status = QtWidgets.QLabel(page)
        self.appearance_status.setWordWrap(True)
        layout.addWidget(self.appearance_status)
        self.pages.addWidget(page)

    def __select_active_scheme(self) -> None:
        app = QtWidgets.QApplication.instance()
        active = app.property("activeColorScheme") or read_active_theme(self.__config_path) or SYSTEM_COLOR_SCHEME
        self.scheme_list.blockSignals(True)
        for row in range(self.scheme_list.count()):
            if self.scheme_list.item(row).data(QtCore.Qt.ItemDataRole.UserRole) == active:
                self.scheme_list.setCurrentRow(row)
        self.scheme_list.blockSignals(False)

    def __scheme_chosen(self, item) -> None:
        if item is None:
            return
        name = item.data(QtCore.Qt.ItemDataRole.UserRole)
        app = QtWidgets.QApplication.instance()
        try:
            apply_color_scheme(app, name)
        except (OSError, ValueError, KeyError) as error:
            logger.error("Unable to apply color scheme %s: %s", name, error)
            self.appearance_status.setText("Unable to apply {}: {}".format(name, error))
            return
        logger.info("Applied color scheme %s", name)
        try:
            set_active_theme(self.__config_path, name)
            self.appearance_status.setText("Color scheme saved.")
        except (OSError, ValueError) as error:
            logger.warning("Color scheme %s applied but not saved: %s", name, error)
            self.appearance_status.setText("Applied, but it could not be saved: {}".format(error))

    def __build_profile_page(self) -> None:
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        form = QtWidgets.QFormLayout()
        self.system_combo = QtWidgets.QComboBox(page)
        self.system_combo.setObjectName("profile_system_combo")
        self.system_combo.currentIndexChanged.connect(self.__profile_system_changed)
        form.addRow("System", self.system_combo)
        layout.addLayout(form)
        self.avatar_label = QtWidgets.QLabel(page)
        self.avatar_label.setObjectName("profile_avatar")
        self.avatar_label.setFixedSize(PROFILE_AVATAR_SIZE, PROFILE_AVATAR_SIZE)
        layout.addWidget(self.avatar_label, 0, QtCore.Qt.AlignmentFlag.AlignHCenter)
        buttons = QtWidgets.QHBoxLayout()
        buttons.addStretch()
        self.choose_avatar_button = QtWidgets.QPushButton("Choose Image…", page)
        self.choose_avatar_button.setObjectName("choose_avatar_button")
        self.choose_avatar_button.clicked.connect(self.choose_avatar)
        self.remove_avatar_button = QtWidgets.QPushButton("Remove", page)
        self.remove_avatar_button.setObjectName("remove_avatar_button")
        self.remove_avatar_button.clicked.connect(self.remove_avatar)
        buttons.addWidget(self.choose_avatar_button)
        buttons.addWidget(self.remove_avatar_button)
        buttons.addStretch()
        layout.addLayout(buttons)
        self.profile_status = QtWidgets.QLabel(page)
        self.profile_status.setObjectName("profile_status")
        self.profile_status.setWordWrap(True)
        self.profile_status.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.profile_status)
        layout.addStretch()
        self.pages.addWidget(page)

    def reload_profile_systems(self) -> None:
        systems = self.__systems_provider()
        selected = self.system_combo.currentData()
        self.system_combo.blockSignals(True)
        self.system_combo.clear()
        for system in systems:
            self.system_combo.addItem(system.label, system)
        row = next((index for index, system in enumerate(systems)
                    if selected is not None and system.session_id == selected.session_id), 0)
        self.system_combo.setCurrentIndex(row if systems else -1)
        self.system_combo.blockSignals(False)
        self.__profile_system_changed()

    def __current_system(self) -> ProfileSystem | None:
        return self.system_combo.currentData()

    def __current_user_id(self) -> str | None:
        system = self.__current_system()
        session = SessionFactory.instance().get_session(system.session_id) if system else None
        user_id = getattr(session, "user_id", None)
        return user_id if user_id not in (None, "") else None

    def __profile_system_changed(self, _index=None) -> None:
        user_id = self.__current_user_id()
        enabled = user_id is not None
        self.choose_avatar_button.setEnabled(enabled)
        self.remove_avatar_button.setEnabled(enabled)
        self.profile_status.setText("" if enabled else
                                    "Sign in to a system with a registered account to set an avatar.")
        self.__refresh_avatar()
        if enabled:
            try:
                self.__controller.request_user_avatars(self.__current_system().session_id, [user_id])
            except (OSError, RuntimeError, ValueError) as error:
                logger.warning("Unable to load avatar: %s", error)

    def __refresh_avatar(self, _session_id=None) -> None:
        system = self.__current_system()
        user_id = self.__current_user_id()
        encoded = self.__controller.avatars_model.get(system.session_id, user_id) if system and user_id else None
        self.avatar_label.setPixmap(avatar_pixmap(
            encoded, system.display_name if system else "", PROFILE_AVATAR_SIZE))

    def choose_avatar(self) -> None:
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Choose Avatar", "", "Images (*.png *.jpg *.jpeg *.bmp *.gif)")
        if not path:
            return
        try:
            encoded = encode_avatar_file(path)
        except AvatarError as error:
            logger.warning("Avatar rejected: %s", error)
            self.profile_status.setText(str(error))
            return
        self.__send_avatar(encoded)

    def remove_avatar(self) -> None:
        self.__send_avatar("")

    def __send_avatar(self, encoded: str) -> None:
        system = self.__current_system()
        if system is None:
            return
        try:
            self.__controller.set_user_avatar(system.session_id, encoded)
            self.profile_status.setText("Saving avatar…")
        except (OSError, RuntimeError, ValueError) as error:
            logger.error("Unable to send avatar: %s", error)
            self.profile_status.setText("Unable to save avatar: {}".format(error))

    @QtCore.pyqtSlot(str)
    def __avatar_saved(self, session_id: str) -> None:
        system = self.__current_system()
        if system is not None and system.session_id == session_id:
            self.profile_status.setText("Avatar saved.")

    @QtCore.pyqtSlot(str, str)
    def __avatar_failed(self, session_id: str, message: str) -> None:
        system = self.__current_system()
        if system is not None and system.session_id == session_id:
            self.profile_status.setText("Unable to save avatar: {}".format(message))
