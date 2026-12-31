# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from datetime import datetime
import logging
import random
from urllib.parse import quote

from PyQt6 import QtCore, QtWidgets
from PyQt6.QtCore import QSettings, Qt, pyqtSlot
from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import (
    QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMessageBox, QPushButton, QVBoxLayout
)

from controller.chat_controller import ChatController
from utils.color_scheme import status_color
from controller.client_controller import ClientController
from controller.services.session.session_factory import SessionFactory
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout
from view.custom_ui_components.custom_ui_controls.compact_layout import contain_layout
from view.custom_ui_components.remote_client.views.base_view import BaseView
from view.custom_ui_components.remote_client.views.chat_message_delegate import ChatMessageDelegate


logger = logging.getLogger(__name__)


class ChatRoomItem(QListWidgetItem):
    def __init__(self, room: dict, created: bool, joined: bool, duplicate_name: bool = False,
                 administrator_access: bool = False):
        owner = room.get("ownerName") or "User {}".format(room.get("createdByUserId", "?"))
        title = "{} ({}; #{})".format(room["roomName"], owner, room["id"]) if duplicate_name else room["roomName"]
        super().__init__(title)
        self.room_key = str(room["id"])
        self.created = created
        self.joined = joined
        self.administrator_access = administrator_access
        self.setData(Qt.ItemDataRole.UserRole, self.room_key)
        detail = "Room #{} | Owner: {} ({})".format(room["id"], owner, room.get("createdByUserId", "?"))
        if created and not joined:
            detail += "\nCreated by you; you have left this room"
        elif created:
            detail += "\nCreated by you"
        elif administrator_access and not joined:
            detail += "\nSuper administrator access (read-only; Join Room to participate)"
        self.setToolTip(detail)


class ChatView(BaseView):
    POLL_INTERVAL_MS = 3000
    MEMBER_REFRESH_INTERVAL_MS = 5000
    OFFLINE_MEMBER_COLOR = QColor(Qt.GlobalColor.darkGray)

    def __init__(self, session_id: str, client_controller: ClientController,
                 chat_controller: ChatController):
        super().__init__(session_id, client_controller)
        self.__chat_controller = chat_controller
        self.__chat_model = self.session.chat_model
        self.__active_room_key = None
        self.__active_room_joined = False
        self.__active_room_created = False
        self.__active_room_administrator_access = False
        self.__active_room_administrator_access = False
        self.__pending_select_room = None
        self.__poll_pending = False
        self.__pending_message_text = None
        self.__read_pending = {}
        self.__rendered_room_key = None
        self.__rendered_members_room_key = None
        self.__pending_room_restore = None
        self.__closing = False
        self.__settings = QSettings(
            QtCore.QSettings.defaultFormat(), QtCore.QSettings.Scope.UserScope, "SubSpace", "SubSpace-UI")
        self.__position_settings_group = "chatPositions/{}/{}/{}".format(
            quote(self.session.address, safe=""), self.session.port,
            quote(str(self.session.user_id), safe=""))
        self.__sender_colors = {}
        self.__unused_sender_colors = []
        # Message shown at the bottom of the viewport; None follows the newest message.
        self.__bottom_anchor = None
        # Per room: (message ID, pixels it extends below the viewport), so a tall bubble keeps its scrolled position.
        self.__held_positions = {}
        self.__position_pending_layout = False

        self.__chat_controller.register_session(self.session)
        self.__chat_model.chat_model_changed.connect(self.chat_model_changed, Qt.ConnectionType.QueuedConnection)
        self.__chat_controller.action_completed.connect(self.chat_action_completed)
        self.__chat_controller.room_kicked.connect(self.room_kicked)
        self.__chat_controller.room_deleted.connect(self.room_deleted)
        self.__chat_controller.push_mode_changed.connect(self.push_mode_changed)
        self.session.users_model.user_model_changed.connect(self.__render_messages)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(4, 4, 4, 4)
        main_layout.setSpacing(4)
        room_actions_layout = ButtonFlowLayout()
        main_layout.addLayout(room_actions_layout)

        self.new_room_button = QPushButton("New Room", self)
        self.new_room_button.clicked.connect(self.create_room)
        room_actions_layout.addWidget(self.new_room_button)
        self.join_room_button = QPushButton("Join Room", self)
        self.join_room_button.clicked.connect(self.join_room)
        room_actions_layout.addWidget(self.join_room_button)
        self.invite_users_button = QPushButton("Invite Users", self)
        self.invite_users_button.clicked.connect(self.invite_users)
        room_actions_layout.addWidget(self.invite_users_button)
        self.leave_room_button = QPushButton("Leave Room", self)
        self.leave_room_button.clicked.connect(self.leave_room)
        room_actions_layout.addWidget(self.leave_room_button)
        self.delete_room_button = QPushButton("Delete Room", self)
        self.delete_room_button.clicked.connect(self.delete_room)
        room_actions_layout.addWidget(self.delete_room_button)
        self.kick_member_button = QPushButton("Kick Selected User", self)
        self.kick_member_button.clicked.connect(self.kick_selected_user)
        room_actions_layout.addWidget(self.kick_member_button)

        content_layout = QHBoxLayout()
        main_layout.addLayout(content_layout)
        room_panel = QVBoxLayout()
        content_layout.addLayout(room_panel, 1)
        room_panel.addWidget(QLabel("Rooms"))
        self.rooms_list = QListWidget(self)
        self.rooms_list.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        self.rooms_list.currentItemChanged.connect(self.room_selection_changed)
        room_panel.addWidget(self.rooms_list)

        member_panel = QVBoxLayout()
        content_layout.addLayout(member_panel, 1)
        member_panel.addWidget(QLabel("Members"))
        self.members_list = QListWidget(self)
        for listing in (self.rooms_list, self.members_list):
            listing.setMinimumHeight(2 * listing.fontMetrics().lineSpacing() + 2 * listing.frameWidth())
            listing.setMaximumHeight(100)
        self.members_list.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        self.members_list.itemSelectionChanged.connect(self.__update_controls)
        member_panel.addWidget(self.members_list)

        message_panel = QVBoxLayout()
        main_layout.addLayout(message_panel, 1)
        self.active_room_label = QLabel("Select a chat room")
        message_panel.addWidget(self.active_room_label)
        self.messages_list = QListWidget(self)
        self.messages_list.setObjectName("chat_transcript")
        message_delegate = ChatMessageDelegate(self.messages_list)
        self.messages_list.setItemDelegate(message_delegate)
        self.messages_list.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        self.messages_list.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.messages_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.messages_list.setResizeMode(QListWidget.ResizeMode.Adjust)
        message_panel.addWidget(self.messages_list, 1)

        compose_layout = QHBoxLayout()
        message_panel.addLayout(compose_layout)
        self.message_input = QLineEdit(self)
        self.message_input.setObjectName("chat_composer")
        self.message_input.setPlaceholderText("Write a message")
        self.message_input.returnPressed.connect(self.send_message)
        compose_layout.addWidget(self.message_input, 1)
        self.send_button = QPushButton("Send", self)
        self.send_button.clicked.connect(self.send_message)
        compose_layout.addWidget(self.send_button)

        self.setStyleSheet("""
            QListWidget#chat_transcript {
                background: palette(base);
                border: 1px solid palette(mid);
                border-radius: 8px;
            }
            QLineEdit#chat_composer {
                background: palette(base);
                border: 1px solid palette(mid);
                border-radius: 12px;
                padding: 3px 9px;
            }
            QLineEdit#chat_composer:focus { border-color: palette(text); }
        """)
        self.messages_list.setMinimumHeight(
            message_delegate.single_line_height() + 2 * self.messages_list.frameWidth() + 6)

        self.status_label = QLabel(self)
        self.status_label.setWordWrap(True)
        main_layout.addWidget(self.status_label)

        self.__poll_timer = QtCore.QTimer(self)
        self.__poll_timer.setInterval(self.POLL_INTERVAL_MS)
        self.__poll_timer.timeout.connect(self.poll_active_room)
        self.__member_refresh_timer = QtCore.QTimer(self)
        self.__member_refresh_timer.setInterval(self.MEMBER_REFRESH_INTERVAL_MS)
        self.__member_refresh_timer.timeout.connect(self.refresh_room_members)
        self.__read_timer = QtCore.QTimer(self)
        self.__read_timer.setSingleShot(True)
        self.__read_timer.setInterval(250)
        self.__read_timer.timeout.connect(self.mark_displayed_messages_read)
        self.messages_list.verticalScrollBar().valueChanged.connect(
            lambda _value: self.__read_timer.start() if self.isVisible() else None)
        self.__reanchor_timer = QtCore.QTimer(self)
        self.__reanchor_timer.setSingleShot(True)
        self.__reanchor_timer.setInterval(0)
        self.__reanchor_timer.timeout.connect(self.__restore_bottom_anchor)
        # Layout changes alter the scroll range (and clamp the value) without a user scroll; re-apply the anchor.
        self.messages_list.verticalScrollBar().rangeChanged.connect(self.__schedule_reanchor)
        self.messages_list.verticalScrollBar().valueChanged.connect(self.__remember_bottom_anchor)
        self.messages_list.viewport().installEventFilter(self)
        QtWidgets.QApplication.instance().aboutToQuit.connect(self.__save_on_shutdown)
        self.session.network_status_model.network_status_model_changed.connect(self.__save_if_visible)
        self.__update_controls()
        contain_layout(self)
        try:
            self.__chat_controller.refresh_rooms(self._session_id)
        except (OSError, RuntimeError, ValueError) as error:
            self.status_label.setText(str(error))

    def __refresh_rooms(self):
        try:
            self.__chat_controller.refresh_rooms(self._session_id)
        except (OSError, RuntimeError, ValueError) as error:
            self.status_label.setText(str(error))

    @pyqtSlot()
    def chat_model_changed(self):
        current_key = self.__active_room_key
        self.rooms_list.blockSignals(True)
        self.rooms_list.clear()
        rooms = {}
        for room in self.__chat_model.created_rooms:
            room_key = str(room["id"])
            if room_key:
                rooms[room_key] = (room, True, room_key in {
                    str(joined["id"]) for joined in self.__chat_model.joined_rooms
                }, False)
        for room in self.__chat_model.joined_rooms:
            room_key = str(room["id"])
            if room_key and room_key not in rooms:
                rooms[room_key] = (room, False, True, False)
            elif room_key in rooms:
                previous_room, created, _joined, admin_access = rooms[room_key]
                rooms[room_key] = (previous_room, created, True, admin_access)
        for room in self.__chat_model.administrator_rooms:
            room_key = str(room["id"])
            if room_key and room_key not in rooms:
                rooms[room_key] = (room, False, False, True)

        names = [room["roomName"] for room, _, _, _ in rooms.values()]
        for room_key, (room, created, joined, admin_access) in sorted(
                rooms.items(), key=lambda entry: (entry[1][0]["roomName"].casefold(), int(entry[0]))):
            item = ChatRoomItem(
                room, created, joined, names.count(room["roomName"]) > 1, admin_access)
            self.rooms_list.addItem(item)
            if room_key == current_key or room_key == self.__pending_select_room:
                self.rooms_list.setCurrentItem(item)
        self.rooms_list.blockSignals(False)
        if current_key is not None:
            self.__active_room_created = any(
                str(room["id"]) == current_key for room in self.__chat_model.created_rooms)
            self.__active_room_joined = any(
                str(room["id"]) == current_key for room in self.__chat_model.joined_rooms)
            self.__active_room_administrator_access = any(
                str(room["id"]) == current_key for room in self.__chat_model.administrator_rooms)

        if self.__pending_select_room in rooms:
            pending = self.__pending_select_room
            self.__pending_select_room = None
            self.select_room(pending)
        elif current_key is not None:
            current = self.rooms_list.currentItem()
            if current is not None:
                self.active_room_label.setText(current.text())
            self.__render_messages()
            self.__render_members()
        self.__update_controls()

    @pyqtSlot()
    def room_selection_changed(self, *_):
        item = self.rooms_list.currentItem()
        if item is not None:
            self.select_room(item.room_key)

    def select_room(self, room_key: str) -> None:
        if not room_key:
            return
        if room_key != self.__active_room_key:
            self.__save_if_visible()
            self.mark_displayed_messages_read()
            self.__pending_room_restore = room_key
            self.__position_pending_layout = False
        self.__active_room_key = room_key
        item = next((self.rooms_list.item(index) for index in range(self.rooms_list.count())
                     if self.rooms_list.item(index).room_key == room_key), None)
        if item is not None and self.rooms_list.currentItem() is not item:
            with QtCore.QSignalBlocker(self.rooms_list):
                self.rooms_list.setCurrentItem(item)
        self.__active_room_created = any(
            str(room["id"]) == room_key for room in self.__chat_model.created_rooms)
        self.__active_room_joined = any(
            str(room["id"]) == room_key for room in self.__chat_model.joined_rooms)
        self.__active_room_administrator_access = any(
            str(room["id"]) == room_key for room in self.__chat_model.administrator_rooms)
        self.active_room_label.setText(item.text() if item is not None else "Room #{}".format(room_key))
        self.status_label.clear()
        self.__render_messages()
        self.__render_members()
        self.__update_controls()
        try:
            self.__chat_controller.get_room_messages(self._session_id, room_key)
        except (OSError, RuntimeError, ValueError) as error:
            self.status_label.setText(str(error))
        self.refresh_room_members()

    @pyqtSlot()
    def refresh_room_members(self):
        if self.__active_room_key is None:
            return
        try:
            self.__chat_controller.get_room_members(self._session_id, self.__active_room_key)
        except (OSError, RuntimeError, ValueError) as error:
            logger.exception("Chat member refresh failed for room %s.", self.__active_room_key)
            self.status_label.setText(str(error))

    def __render_members(self):
        selected = self.members_list.selectedItems()
        selected_user_id = selected[0].data(Qt.ItemDataRole.UserRole) if selected and \
            self.__rendered_members_room_key == self.__active_room_key else None
        self.members_list.clear()
        self.__rendered_members_room_key = self.__active_room_key
        if self.__active_room_key is None:
            return
        created_room_keys = {
            str(room["id"]) for room in self.__chat_model.created_rooms
        }
        creator_user_id = str(self.session.user_id) if self.__active_room_key in created_room_keys else None
        members = self.__chat_model.members_for_room(self.__active_room_key)
        for member in sorted(members, key=lambda entry: (
                str(entry.get("status", "")).upper() != "ONLINE",
                str(entry.get("userName", "")).casefold())):
            user_id = str(member.get("userId", ""))
            name = member.get("userName") or "User " + user_id
            online = str(member.get("status", "")).upper() == "ONLINE"
            invited = str(member.get("membershipStatus", "JOINED")).upper() == "INVITED"
            item = QListWidgetItem(name + (" (invited)" if invited else ""))
            item.setData(Qt.ItemDataRole.UserRole, user_id)
            administrator = member.get("administrator")
            item.setData(Qt.ItemDataRole.UserRole + 1, administrator if isinstance(administrator, bool) else None)
            item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            item.setToolTip(("Online" if online else "Offline") +
                            ("; Invitation pending" if invited else ""))
            if user_id == creator_user_id:
                item.setForeground(status_color("attention"))
            elif not online:
                item.setForeground(self.OFFLINE_MEMBER_COLOR)
            self.members_list.addItem(item)
            if selected_user_id is not None and user_id == selected_user_id:
                self.members_list.setCurrentItem(item)
        self.__update_controls()

    def __render_messages(self):
        preserve_position = self.isVisible() and self.__pending_room_restore is None and \
            self.__rendered_room_key == self.__active_room_key and self.messages_list.count() > 0
        was_at_bottom = preserve_position and self.__bottom_anchor is None
        visible_message_id = self.__bottom_anchor if preserve_position else None
        self.messages_list.clear()
        if self.__active_room_key is None:
            self.__rendered_room_key = None
            self.__bottom_anchor = None
            return
        users = self.session.users_model.contents or []
        usernames = {
            str(user.get("id")): user.get("username") or
            " ".join(part for part in (user.get("firstName"), user.get("lastName")) if part)
            for user in users
        }
        for message in self.__chat_model.messages_for_room(self.__active_room_key):
            user_id = str(message.get("fromUserId", ""))
            author = usernames.get(user_id) or "User " + user_id
            created_at = int(message.get("createdAtEpochMs", 0))
            timestamp = datetime.fromtimestamp(created_at / 1000).strftime("%Y-%m-%d %H:%M:%S") \
                if created_at else ""
            caption = f"{author}  {timestamp}" if timestamp else author
            body = str(message.get("message", ""))
            item = QListWidgetItem(f"{caption}\n{body}")
            item.setData(Qt.ItemDataRole.UserRole, str(message.get("id", "")))
            item.setData(ChatMessageDelegate.CAPTION_ROLE, caption)
            item.setData(ChatMessageDelegate.BODY_ROLE, body)
            item.setToolTip(caption)
            item.setForeground(self.__sender_color(user_id))
            item.setTextAlignment(
                (Qt.AlignmentFlag.AlignRight if user_id == str(self.session.user_id) else Qt.AlignmentFlag.AlignLeft) | Qt.AlignmentFlag.AlignBottom)
            self.messages_list.addItem(item)
        self.messages_list.doItemsLayout()
        if self.messages_list.count() and self.messages_list.viewport().height() <= 0:
            self.__position_pending_layout = True
        saved_message_id = self.__saved_message_id()
        last_read_message_id = self.__chat_model.last_read_message_id_for_room(self.__active_room_key)
        target_message_id = visible_message_id if visible_message_id is not None else \
            saved_message_id or last_read_message_id
        target_item = next((self.messages_list.item(index) for index in range(self.messages_list.count())
                            if str(self.messages_list.item(index).data(Qt.ItemDataRole.UserRole)) == str(target_message_id)), None)
        if target_item is None and saved_message_id is not None and not preserve_position:
            target_item = next((self.messages_list.item(index) for index in range(self.messages_list.count())
                                if str(self.messages_list.item(index).data(Qt.ItemDataRole.UserRole)) ==
                                str(last_read_message_id)), None)
        anchor = None
        offset = self.__held_offset(target_message_id)
        if target_item is not None and not was_at_bottom and \
                (self.messages_list.row(target_item) < self.messages_list.count() - 1 or offset > 0):
            # Keep the target even when the viewport is not laid out yet; the next resize scrolls to it.
            anchor = target_item.data(Qt.ItemDataRole.UserRole)
        if self.messages_list.verticalScrollBar().maximum() > 0:
            if anchor is not None:
                self.__scroll_item_bottom_to(target_item, offset)
            else:
                self.messages_list.scrollToBottom()
        self.__bottom_anchor = anchor
        self.__hold_position(anchor, offset)
        logger.debug("Displaying chat room %s through message %s (messages=%s, saved=%s, read=%s, pending=%s).",
                     self.__active_room_key, self.__last_visible_message_id(), self.messages_list.count(),
                     saved_message_id, last_read_message_id, self.__pending_room_restore)
        self.__rendered_room_key = self.__active_room_key
        if self.isVisible() and self.__pending_room_restore is None:
            self.__read_timer.start()

    def __sender_color(self, user_id: str) -> QColor:
        if user_id not in self.__sender_colors:
            if not self.__unused_sender_colors:
                palette = self.messages_list.palette()
                colors = [palette.color(role) for role in (
                    QPalette.ColorRole.Text, QPalette.ColorRole.Link, QPalette.ColorRole.LinkVisited, QPalette.ColorRole.BrightText)]
                colors.extend(status_color(role) for role in ("attention", "outgoing"))
                self.__unused_sender_colors = list({color.name(): color for color in colors}.values())
                random.shuffle(self.__unused_sender_colors)
            self.__sender_colors[user_id] = self.__unused_sender_colors.pop()
        return self.__sender_colors[user_id]

    def __position_settings_key(self) -> str:
        return "{}/{}/messageId".format(
            self.__position_settings_group, quote(self.__active_room_key, safe=""))

    def __saved_message_id(self):
        stored = self.__settings.value(self.__position_settings_key(), "", type=str)
        if not stored:
            return None
        if not stored.isascii() or not stored.isdigit() or int(stored) <= 0:
            logger.warning("Invalid saved chat position for room %s.", self.__active_room_key)
            return None
        return int(stored)

    def __save_view_position(self):
        if self.__closing or self.__active_room_key is None or self.__pending_room_restore is not None \
                or self.__position_pending_layout:
            return
        message_id = self.__last_visible_message_id()
        if message_id is None:
            return
        key = self.__position_settings_key()
        if self.__settings.value(key, "", type=str) == str(message_id):
            return
        logger.debug("Saving chat view position for room %s at message %s.",
                     self.__active_room_key, message_id)
        self.__settings.setValue(key, message_id)
        self.__settings.sync()
        if self.__settings.status() != QtCore.QSettings.Status.NoError:
            logger.error("Could not save chat view position for room %s.", self.__active_room_key)
            self.status_label.setText("Could not save chat position; check local settings permissions.")
        else:
            logger.debug("Saved chat view position for room %s.", self.__active_room_key)

    def __save_if_visible(self):
        if self.isVisible():
            self.__save_view_position()

    def __save_on_shutdown(self):
        self.__save_if_visible()
        self.__closing = True

    def eventFilter(self, watched, event):
        if watched is self.messages_list.viewport() and event.type() == QtCore.QEvent.Type.Resize and \
                self.messages_list.count() > 0:
            # Qt keeps the top row fixed on resize; chat positions are anchored to the bottom row.
            self.__reanchor_timer.start()
        return super().eventFilter(watched, event)

    def __schedule_reanchor(self, *_range):
        if self.messages_list.count() > 0:
            self.__reanchor_timer.start()

    def __remember_bottom_anchor(self, _value=None):
        if self.__position_pending_layout or self.__reanchor_timer.isActive() or self.messages_list.count() == 0 or \
                self.messages_list.viewport().height() <= 0:
            return
        scrollbar = self.messages_list.verticalScrollBar()
        item = None if scrollbar.value() >= scrollbar.maximum() else self.__last_visible_item()
        self.__bottom_anchor = None if item is None else item.data(Qt.ItemDataRole.UserRole)
        self.__hold_position(self.__bottom_anchor, 0 if item is None else self.__item_bottom_offset(item))

    def __restore_bottom_anchor(self):
        if self.messages_list.count() == 0 or self.messages_list.viewport().height() <= 0:
            return
        self.messages_list.doItemsLayout()
        anchor = self.__bottom_anchor
        item = None if anchor is None else next(
            (self.messages_list.item(index) for index in range(self.messages_list.count())
             if self.messages_list.item(index).data(Qt.ItemDataRole.UserRole) == anchor), None)
        if item is not None:
            self.__scroll_item_bottom_to(item, self.__held_offset(anchor))
        else:
            self.messages_list.scrollToBottom()
        self.__position_pending_layout = False
        logger.debug("Kept chat room %s anchored at message %s after a resize.",
                     self.__active_room_key, anchor or "latest")

    def __hold_position(self, message_id, offset: int) -> None:
        if message_id is None:
            self.__held_positions.pop(self.__active_room_key, None)
        else:
            self.__held_positions[self.__active_room_key] = (str(message_id), offset)

    def __held_offset(self, message_id) -> int:
        held_id, offset = self.__held_positions.get(self.__active_room_key, (None, 0))
        return offset if message_id is not None and held_id == str(message_id) else 0

    def __item_bottom_offset(self, item) -> int:
        rect = self.messages_list.visualItemRect(item)
        return max(0, rect.y() + rect.height() - self.messages_list.viewport().height())

    def __scroll_item_bottom_to(self, item, offset: int) -> None:
        # scrollToItem snaps to the top of a bubble taller than the viewport, so scroll by pixels instead.
        rect = self.messages_list.visualItemRect(item)
        scrollbar = self.messages_list.verticalScrollBar()
        scrollbar.setValue(scrollbar.value() + rect.y() + rect.height() -
                           self.messages_list.viewport().height() - offset)

    def __last_visible_item(self):
        viewport = self.messages_list.viewport()
        # A collapsed viewport shows nothing, so it must not be saved or marked read as a position.
        if self.messages_list.count() == 0 or viewport.height() <= 0:
            return None
        item = self.messages_list.itemAt(5, max(0, viewport.height() - 2))
        return item if item is not None else self.messages_list.item(self.messages_list.count() - 1)

    def __last_visible_message_id(self):
        item = self.__last_visible_item()
        return None if item is None else item.data(Qt.ItemDataRole.UserRole)

    @pyqtSlot(str, bool)
    def push_mode_changed(self, session_id, enabled):
        if session_id != self._session_id:
            return
        self.__update_controls()
        if self.__chat_model.is_administrator:
            try:
                self.__chat_controller.get_all_rooms(self._session_id)
            except (OSError, RuntimeError, ValueError) as error:
                self.status_label.setText(str(error))
        if enabled:
            self.__poll_timer.stop()
            if self.__active_room_key is not None:
                self.__chat_controller.get_room_messages(self._session_id, self.__active_room_key)
            self.__read_timer.start()
        elif self.isVisible() and (self.__active_room_joined or self.__active_room_administrator_access):
            self.__poll_timer.start()

    @pyqtSlot()
    def mark_displayed_messages_read(self):
        room = self.__active_room_key
        if not self.isVisible() or self.__pending_room_restore is not None or self.__position_pending_layout:
            return
        self.__save_view_position()
        if not self.__active_room_joined:
            return
        visible_id = self.__last_visible_message_id()
        try:
            message_id = int(visible_id)
        except (TypeError, ValueError):
            return
        if message_id <= self.__chat_model.last_read_message_id_for_room(room) or room in self.__read_pending:
            return
        self.__read_pending[room] = message_id
        def timed_out():
            if self.__read_pending.get(room) == message_id:
                self.status_label.setText("Timed out confirming chat read position; restart the UI to retry.")
        timer = QtCore.QTimer(self)
        timer.setSingleShot(True)
        timer.timeout.connect(timed_out)
        timer.timeout.connect(timer.deleteLater)
        timer.start(10000)
        try:
            logger.debug("Marking chat room %s read through message %s.", room, message_id)
            self.__chat_controller.mark_room_read(self._session_id, room, message_id)
        except (OSError, RuntimeError, ValueError) as error:
            self.__read_pending.pop(room, None)
            logger.exception("Could not mark chat room %s read.", room)
            self.status_label.setText(str(error))

    def __update_controls(self):
        self.leave_room_button.setEnabled(self.__active_room_key is not None and self.__active_room_joined)
        self.delete_room_button.setEnabled(self.__active_room_key is not None and (
            self.__active_room_created or self.__chat_model.is_administrator))
        self.invite_users_button.setEnabled(self.__active_room_key is not None and self.__active_room_joined)
        self.send_button.setEnabled(self.__active_room_key is not None and self.__active_room_joined)
        self.message_input.setEnabled(self.__active_room_key is not None and self.__active_room_joined)
        self.kick_member_button.setEnabled(self.__can_kick_member(self.members_list.currentItem()))

    def __can_kick_member(self, item):
        return self.__active_room_key is not None and \
            (self.__active_room_created or self.__chat_model.is_administrator) and \
            item is not None and bool(item.data(Qt.ItemDataRole.UserRole)) and \
            str(item.data(Qt.ItemDataRole.UserRole)) != str(self.session.user_id) and \
            item.data(Qt.ItemDataRole.UserRole + 1) is False

    @pyqtSlot()
    def kick_selected_user(self):
        item = self.members_list.currentItem()
        if not self.__can_kick_member(item):
            return
        target_user_id = str(item.data(Qt.ItemDataRole.UserRole))
        answer = QMessageBox.question(
            self, "Remove room member",
            "Remove {} from {} and revoke their invitation?".format(
                item.text(), self.active_room_label.text()),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.__chat_controller.kick_room_member(
                self._session_id, self.__active_room_key, int(target_user_id))
        except (OSError, RuntimeError, ValueError) as error:
            self.status_label.setText(str(error))

    @pyqtSlot(str, str)
    def room_kicked(self, session_id, room_key):
        if session_id != self._session_id or room_key != self.__active_room_key:
            return
        self.__clear_active_room("You were removed from this chat room.")

    @pyqtSlot(str, str)
    def room_deleted(self, session_id, room_key):
        if session_id != self._session_id:
            return
        if self.__pending_select_room == room_key:
            self.__pending_select_room = None
        if room_key == self.__active_room_key:
            logger.info("Chat room %s was deleted.", room_key)
            self.__clear_active_room("This chat room was deleted.")

    def __clear_active_room(self, message):
        self.__active_room_key = None
        self.__active_room_joined = False
        self.__active_room_created = False
        self.__active_room_administrator_access = False
        self.__rendered_room_key = None
        self.__pending_room_restore = None
        self.rooms_list.blockSignals(True)
        self.rooms_list.clearSelection()
        self.rooms_list.blockSignals(False)
        self.active_room_label.setText("Select a chat room")
        self.messages_list.clear()
        self.members_list.clear()
        self.message_input.clear()
        self.status_label.setText(message)
        self.__update_controls()

    @pyqtSlot()
    def create_room(self):
        room_key, accepted = QtWidgets.QInputDialog.getText(self, "Create chat room", "Room name:")
        room_key = room_key.strip()
        if not accepted or not room_key:
            return
        if any(str(room.get("roomName", "")) == room_key
               for room in self.__chat_model.created_rooms):
            self.status_label.setText("You already own a room with that name.")
            return
        try:
            self.__chat_controller.start_room(self._session_id, room_key)
        except (OSError, RuntimeError, ValueError) as error:
            self.__pending_select_room = None
            self.status_label.setText(str(error))

    @pyqtSlot()
    def join_room(self):
        selected = self.rooms_list.currentItem()
        if self.__chat_model.is_administrator and selected is not None and not selected.joined:
            room_key = selected.room_key
        else:
            room_key, accepted = QtWidgets.QInputDialog.getText(
                self, "Join chat room", "Room ID (shown in room details or your invitation):")
            room_key = room_key.strip()
            if not accepted or not room_key:
                return
        try:
            logger.info("Requesting membership of chat room %s.", room_key)
            self.__chat_controller.join_room(self._session_id, room_key)
        except (OSError, RuntimeError, ValueError) as error:
            logger.exception("Could not join chat room %s.", room_key)
            self.status_label.setText(str(error))

    @pyqtSlot()
    def invite_users(self):
        if self.__active_room_key is None:
            return
        users = self.session.users_model.contents or []
        current_user_id = str(self.session.user_id)
        candidates = [user for user in users if str(user.get("id", "")) != current_user_id]
        if not candidates:
            self.status_label.setText("No other users are available to invite.")
            return

        dialog = QDialog(self)
        dialog.setWindowTitle("Invite users to {0}".format(self.active_room_label.text()))
        layout = QVBoxLayout(dialog)
        user_list = QListWidget(dialog)
        user_list.setSelectionMode(QListWidget.SelectionMode.MultiSelection)
        for user in candidates:
            user_id = str(user.get("id", ""))
            name = user.get("username") or " ".join(
                part for part in (user.get("firstName"), user.get("lastName")) if part)
            item = QListWidgetItem("{0} ({1})".format(name or "User", user_id))
            item.setData(Qt.ItemDataRole.UserRole, user_id)
            user_list.addItem(item)
        layout.addWidget(user_list)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, parent=dialog)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        invitee_ids = [item.data(Qt.ItemDataRole.UserRole) for item in user_list.selectedItems()]
        if not invitee_ids:
            self.status_label.setText("Select at least one user to invite.")
            return
        try:
            self.__chat_controller.invite_to_room(self._session_id, self.__active_room_key, invitee_ids)
            self.status_label.setText("Invitation sent.")
        except (OSError, RuntimeError, ValueError) as error:
            self.status_label.setText(str(error))

    @pyqtSlot()
    def leave_room(self):
        if self.__active_room_key is None:
            return
        answer = QMessageBox.question(
            self, "Leave chat room", "Leave {0}?".format(self.active_room_label.text()),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes:
            try:
                self.__chat_controller.leave_room(self._session_id, self.__active_room_key)
            except (OSError, RuntimeError, ValueError) as error:
                self.status_label.setText(str(error))

    @pyqtSlot()
    def delete_room(self):
        if self.__active_room_key is None:
            return
        answer = QMessageBox.question(
            self, "Delete chat room",
            "Permanently delete {0} and all of its messages?".format(self.active_room_label.text()),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes:
            try:
                logger.info("Requesting deletion of chat room %s.", self.__active_room_key)
                self.__chat_controller.delete_room(self._session_id, self.__active_room_key)
            except (OSError, RuntimeError, ValueError) as error:
                logger.exception("Could not delete chat room %s.", self.__active_room_key)
                self.status_label.setText(str(error))

    @pyqtSlot()
    def send_message(self):
        if self.__active_room_key is None or not self.__active_room_joined:
            return
        composer_text = self.message_input.text()
        text = composer_text.strip()
        if not text:
            return
        self.__pending_message_text = composer_text
        try:
            self.__chat_controller.send_message(self._session_id, self.__active_room_key, text)
        except (OSError, RuntimeError, ValueError) as error:
            self.status_label.setText(str(error))
            self.__pending_message_text = None

    @pyqtSlot()
    def poll_active_room(self):
        if self.__chat_model.push_enabled or self.__active_room_key is None or not (
                self.__active_room_joined or self.__active_room_administrator_access) or self.__poll_pending:
            return
        messages = self.__chat_model.messages_for_room(self.__active_room_key)
        since_epoch_ms = max((int(message.get("createdAtEpochMs", 0)) for message in messages), default=0)
        try:
            self.__chat_controller.get_messages(self._session_id, self.__active_room_key, since_epoch_ms)
            self.__poll_pending = True
        except (OSError, RuntimeError, ValueError) as error:
            self.status_label.setText(str(error))

    @pyqtSlot(str, str, str, str, str)
    def chat_action_completed(self, session_id: str, action: str, room_key: str,
                              response_code: str, error_message: str):
        if session_id != self._session_id:
            return
        if action == "GET_CHAT_CAPABILITIES":
            return
        if action == "MARK_ROOM_READ":
            position = self.__read_pending.pop(room_key, None)
            if response_code == "OK" and position is not None:
                self.__chat_model.set_last_read_message_id_for_room(room_key, position)
                logger.debug("Confirmed chat read position for room %s at message %s.", room_key, position)
                self.__read_timer.start()
        if action == "GET_MESSAGES":
            self.__poll_pending = False
        if response_code == "OK":
            self.status_label.clear()
            if action in {"GET_ROOM_MESSAGES_WITH_READ_POSITION", "GET_MESSAGES_AFTER_ID"} and \
                    room_key == self.__pending_room_restore:
                self.__pending_room_restore = None
                self.__rendered_room_key = None
                self.__render_messages()
                logger.debug("Restored chat view position for room %s.", room_key)
            elif action == "START_ROOM":
                self.__pending_select_room = room_key
            elif action == "JOIN_ROOM":
                self.__pending_select_room = room_key
                logger.info("Joined chat room %s.", room_key)
            elif action in {"LEAVE_ROOM", "DELETE_ROOM"} and room_key == self.__active_room_key:
                if action == "DELETE_ROOM":
                    logger.info("Deleted chat room %s.", room_key)
                self.__active_room_key = None
                self.__active_room_joined = False
                self.__active_room_created = False
                self.__pending_room_restore = None
                self.rooms_list.blockSignals(True)
                self.rooms_list.clearSelection()
                self.rooms_list.blockSignals(False)
                self.active_room_label.setText("Select a chat room")
                self.messages_list.clear()
                self.members_list.clear()
                self.message_input.clear()
                self.__update_controls()
            elif action == "SEND_MESSAGE" and room_key == self.__active_room_key:
                if self.message_input.text() == self.__pending_message_text:
                    self.message_input.clear()
                self.__pending_message_text = None
            elif action == "KICK_ROOM_MEMBER" and room_key == self.__active_room_key:
                self.refresh_room_members()
        elif response_code not in {"", "NOT_FOUND"}:
            if action in {"START_ROOM", "JOIN_ROOM"}:
                if self.__pending_select_room == room_key:
                    self.__pending_select_room = None
            if action == "START_ROOM" and response_code == "BAD_REQUEST" and error_message in {"", "BAD_REQUEST"}:
                message = "Could not create room '{}': you may already own a room with that name. Choose another name.".format(
                    room_key)
            elif response_code == "NOT_AUTHORIZED" and error_message in {"", "NOT_AUTHORIZED"}:
                message = "Not authorized for '{}'. You must have permission and join the room before sending.".format(
                    room_key)
            else:
                message = error_message or "Chat request failed: {0}".format(response_code)
            if action == "GET_ROOM_MEMBERS":
                logger.warning("Chat member refresh failed for room %s: %s.", room_key, response_code)
            elif action in {"JOIN_ROOM", "DELETE_ROOM"}:
                logger.warning("Chat room action %s failed for room %s: %s.", action, room_key, response_code)
            self.status_label.setText(message)

    def showEvent(self, event):
        super().showEvent(event)
        self.__rendered_room_key = None
        self.__render_messages()
        if not self.__chat_model.push_enabled:
            self.__poll_timer.start()
        else:
            self.__read_timer.start()
        self.__member_refresh_timer.start()
        self.__refresh_rooms()
        self.refresh_room_members()

    def hideEvent(self, event):
        self.__save_view_position()
        self.mark_displayed_messages_read()
        self.__poll_timer.stop()
        self.__read_timer.stop()
        self.__member_refresh_timer.stop()
        super().hideEvent(event)
