# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import logging
from html import escape
from uuid import uuid4

from PyQt6 import QtCore, QtGui, QtWidgets

from utils.about_dialog import add_about_menu
from view.custom_ui_components.remote_client.service_visibility import ServiceVisibility


logger = logging.getLogger(__name__)
COMPONENT = "WelcomeComponent"
READ_FEED = "GET_WELCOME_FEED"
ADD_CARD = "ADD_FEED_CARD"
EDIT_CARD = "UPDATE_FEED_CARD"
DELETE_CARD = "DELETE_FEED_CARD"
COMMENT = "COMMENT_ON_FEED_CARD"
EDIT_COMMENT = "UPDATE_FEED_COMMENT"
DELETE_COMMENT = "DELETE_FEED_COMMENT"
REACT = "REACT_TO_FEED_CARD"
REACT_COMMENT = "REACT_TO_FEED_COMMENT"
LIKE_ICON, DISLIKE_ICON = "\U0001f44d", "\U0001f44e"
REACTION_OPTIONS = (("like", LIKE_ICON), ("dislike", DISLIKE_ICON))
DEFAULT_CARD_COLOR = "#e7f0fb"
RECENT_CARD_COLORS_KEY = "WelcomeFeed/RecentCardColors"
MAX_RECENT_CARD_COLORS = 10
MAX_IMAGES = 3
MAX_IMAGE_BYTES = 512 * 1024
MAX_IMAGE_SIDE = 1024


def display_timestamp(iso_time: str) -> str:
    timestamp = QtCore.QDateTime.fromString(iso_time, QtCore.Qt.DateFormat.ISODate)
    if not timestamp.isValid():
        return iso_time
    return timestamp.toLocalTime().toString("yyyy-MM-dd HH:mm:ss t")


def author_and_timestamp(item: dict) -> str:
    author = escape(item.get("authorName") or "Unknown author")
    return f"{author} · {escape(display_timestamp(item['createdAt']))}"


def plain_html(text: str) -> str:
    return escape(text).replace("\n", "<br>")


def reaction_label(reaction: str, selected: bool, *, comment: bool = False) -> str:
    if selected:
        return f"Remove comment {reaction}" if comment else f"Remove {reaction}"
    return f"{reaction.title()} comment" if comment else reaction.title()


def next_reaction(item: dict, reaction: str) -> str:
    return "NONE" if item["reaction"] == reaction.upper() else reaction.upper()


def card_colors(value):
    color = QtGui.QColor(value or DEFAULT_CARD_COLOR)
    if not color.isValid():
        color = QtGui.QColor(DEFAULT_CARD_COLOR)
    channels = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
                for v in (color.redF(), color.greenF(), color.blueF())]
    luminance = sum(value * weight for value, weight in zip(channels, (0.2126, 0.7152, 0.0722)))
    return color.name(), "#000000" if luminance >= 0.179 else "#ffffff"


class CardColorPicker(QtWidgets.QColorDialog):
    def __init__(self, color: str, parent: QtWidgets.QWidget):
        super().__init__(QtGui.QColor(color), parent)
        self.setOption(self.ColorDialogOption.DontUseNativeDialog)
        self.setWindowTitle("Choose card color")
        self.settings = QtCore.QSettings(
            QtCore.QSettings.defaultFormat(), QtCore.QSettings.Scope.UserScope, "SubSpace", "SubSpace-UI")
        self.recent_colors = self.settings.value(RECENT_CARD_COLORS_KEY, [], type=list)[:MAX_RECENT_CARD_COLORS]
        if self.recent_colors:
            presets = QtWidgets.QWidget()
            row = QtWidgets.QHBoxLayout(presets)
            row.setContentsMargins(0, 0, 0, 0)
            row.addWidget(QtWidgets.QLabel("Recent colors:"))
            for value in self.recent_colors:
                button = QtWidgets.QPushButton()
                button.setFixedSize(26, 26)
                button.setAutoDefault(False)
                button.setAccessibleName(value)
                button.setToolTip(value)
                button.setStyleSheet(f"background-color: {value};")
                button.clicked.connect(lambda checked=False, preset=value: self.setCurrentColor(QtGui.QColor(preset)))
                row.addWidget(button)
            row.addStretch()
            self.layout().addWidget(presets)

    def remember_color(self, color: str) -> None:
        recent = [color, *(value for value in self.recent_colors if value != color)]
        self.settings.setValue(RECENT_CARD_COLORS_KEY, recent[:MAX_RECENT_CARD_COLORS])
        self.settings.sync()
        if self.settings.status() != QtCore.QSettings.Status.NoError:
            logger.warning("Could not save recent Welcome feed card colors: %s", self.settings.status().name)


def encode_image(image: QtGui.QImage) -> str:
    while True:
        data = QtCore.QByteArray()
        buffer = QtCore.QBuffer(data)
        if not buffer.open(QtCore.QIODevice.OpenModeFlag.WriteOnly) or not image.save(buffer, "PNG"):
            raise ValueError("Could not convert to PNG.")
        if data.size() <= MAX_IMAGE_BYTES:
            return base64.b64encode(bytes(data)).decode("ascii")
        if image.size() == QtCore.QSize(1, 1):
            raise ValueError("The PNG cannot fit within 512 KiB.")
        image = image.scaled(max(1, image.width() // 2), max(1, image.height() // 2),
                             QtCore.Qt.AspectRatioMode.KeepAspectRatio, QtCore.Qt.TransformationMode.SmoothTransformation)


class FeedRequestState(QtCore.QObject):
    completed = QtCore.pyqtSignal(object, str)
    busy_changed = QtCore.pyqtSignal(bool)

    def __init__(self, session_id, controller, parent):
        super().__init__(parent)
        self.session_id = session_id
        self.controller = controller
        self.request_id = None
        self.timer = QtCore.QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.timed_out)
        controller.feed_response.connect(self.receive)

    @property
    def busy(self) -> bool:
        return self.request_id is not None

    def send(self, action, feed_id, **fields):
        self.request_id = str(uuid4())
        self.busy_changed.emit(True)
        self.timer.start(15000)
        try:
            self.controller.request_feed(self.session_id, self.request_id, action, {"feedId": feed_id, **fields})
        except (OSError, RuntimeError) as error:
            logger.warning("Unable to send Welcome feed request (%s): %s", action, type(error).__name__)
            self.receive(self.request_id, None, "Could not reach the Welcome feed server.")

    @QtCore.pyqtSlot()
    def timed_out(self):
        self.receive(self.request_id, None, "The feed request timed out. Refresh before retrying.")

    @QtCore.pyqtSlot(str, object, str)
    def receive(self, request_id, feed, error):
        if self.request_id is None or request_id != self.request_id:
            return
        self.cancel()
        self.completed.emit(feed, error)

    def cancel(self):
        self.timer.stop()
        self.request_id = None
        self.busy_changed.emit(False)


class ImageAttachments(QtWidgets.QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.images = QtWidgets.QListWidget()
        self.images.setMinimumHeight(36)
        self.images.setMaximumHeight(85)
        self.images.setIconSize(QtCore.QSize(48, 48))
        layout.addWidget(self.images)
        controls = QtWidgets.QHBoxLayout()
        layout.addLayout(controls)
        self.add_button = QtWidgets.QPushButton("Add images…")
        controls.addWidget(self.add_button)
        remove = QtWidgets.QPushButton("Remove image")
        controls.addWidget(remove)
        controls.addStretch()
        self.status = QtWidgets.QLabel()
        self.status.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.add_button.clicked.connect(self.choose_images)
        remove.clicked.connect(self.remove_selected)

    def values(self) -> list[str]:
        return [self.images.item(i).data(QtCore.Qt.ItemDataRole.UserRole) for i in range(self.images.count())]

    def add_image(self, value: str, name: str):
        pixmap = QtGui.QPixmap()
        if not pixmap.loadFromData(base64.b64decode(value), "PNG"):
            raise ValueError("Unable to display the attached image.")
        item = QtWidgets.QListWidgetItem(QtGui.QIcon(pixmap), name)
        item.setData(QtCore.Qt.ItemDataRole.UserRole, value)
        self.images.addItem(item)

    def remove_selected(self):
        if self.images.currentRow() >= 0:
            self.images.takeItem(self.images.currentRow())
        self.status.clear()

    def choose_images(self):
        paths, _ = QtWidgets.QFileDialog.getOpenFileNames(
            self, "Add feed images", "", "Images (*.png *.jpg *.jpeg *.webp *.bmp *.gif)")
        if len(paths) + self.images.count() > MAX_IMAGES:
            self.status.setText("Attach at most three images.")
            return
        errors = []
        for path in paths:
            name = QtCore.QFileInfo(path).fileName()
            reader = QtGui.QImageReader(path)
            reader.setAutoTransform(True)
            size = reader.size()
            if size.isValid() and max(size.width(), size.height()) > MAX_IMAGE_SIDE:
                reader.setScaledSize(size.scaled(MAX_IMAGE_SIDE, MAX_IMAGE_SIDE, QtCore.Qt.AspectRatioMode.KeepAspectRatio))
            image = reader.read()
            if image.isNull():
                errors.append(f"{name}: {reader.errorString()}")
                continue
            try:
                self.add_image(encode_image(image), name)
            except ValueError as error:
                errors.append(f"{name}: {error}")
        self.status.setText("\n".join(errors))


class FeedEditor(QtWidgets.QDialog):
    def __init__(self, session, controller, feed_id, parent, card_id=None, new_card=False, focus_action=None,
                 comment_id=None):
        super().__init__(parent)
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_DeleteOnClose)
        # Cocoa presents parented window-modal dialogs as sheets, which it positions itself.
        self.setWindowModality(QtCore.Qt.WindowModality.ApplicationModal)
        self.session = session
        self.controller = controller
        self.feed_id = int(feed_id)
        self.card_id = card_id
        self.new_card = new_card
        self.focus_action = focus_action
        self.comment_id = comment_id
        self.card = None
        self.action = READ_FEED
        self.services = ServiceVisibility(session.available_services_model, self)
        self.state = FeedRequestState(session.id, controller, self)
        self.state.completed.connect(self.received)
        self.state.busy_changed.connect(self.update_controls)
        self.services.changed.connect(self.update_controls)
        self.setWindowTitle("Feed Card" if card_id is not None or new_card else "Welcome Feed")
        self.resize(690, 650)

        layout = QtWidgets.QVBoxLayout(self)
        self.about_action = add_about_menu(self, "SubSpace Feed Editor",
                                           description="Reads and edits Welcome Feed cards and comments.")
        self.content = QtWidgets.QTextBrowser()
        self.content.setMinimumHeight(48)
        self.content.setOpenLinks(False)
        self.content.anchorClicked.connect(self.open_card_link)
        layout.addWidget(self.content, 1)

        self.edit_fields = QtWidgets.QGroupBox("Card")
        form = QtWidgets.QFormLayout(self.edit_fields)
        self.title_input = QtWidgets.QLineEdit()
        self.title_input.setMaxLength(200)
        form.addRow("Title", self.title_input)
        self.body_input = QtWidgets.QPlainTextEdit()
        self.body_input.setMinimumHeight(48)
        self.body_input.setMaximumHeight(90)
        form.addRow("Text", self.body_input)
        self.color_button = QtWidgets.QPushButton()
        self.color_button.clicked.connect(self.choose_color)
        self.set_card_color(DEFAULT_CARD_COLOR)
        form.addRow("Card color", self.color_button)
        self.card_images = ImageAttachments(self.edit_fields)
        form.addRow("Images", self.card_images)
        self.save_button = QtWidgets.QPushButton("Save card")
        self.save_button.clicked.connect(self.save_card)
        form.addRow(self.save_button)
        layout.addWidget(self.edit_fields)

        self.comment_fields = QtWidgets.QGroupBox("Edit comment" if comment_id is not None else "Add a comment")
        comment_layout = QtWidgets.QVBoxLayout(self.comment_fields)
        self.comment_input = QtWidgets.QPlainTextEdit()
        self.comment_input.setMinimumHeight(48)
        self.comment_input.setMaximumHeight(80)
        comment_layout.addWidget(self.comment_input)
        self.comment_images = ImageAttachments(self.comment_fields)
        comment_layout.addWidget(self.comment_images)
        self.comment_button = QtWidgets.QPushButton("Save comment" if comment_id is not None else "Post comment")
        self.comment_button.clicked.connect(self.post_comment)
        comment_layout.addWidget(self.comment_button)
        layout.addWidget(self.comment_fields)

        self.status = QtWidgets.QLabel()
        self.status.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        controls = QtWidgets.QHBoxLayout()
        layout.addLayout(controls)
        self.like_button = self.add_button(controls, LIKE_ICON + " Like", lambda: self.react("LIKE"))
        self.dislike_button = self.add_button(controls, DISLIKE_ICON + " Dislike", lambda: self.react("DISLIKE"))
        self.new_button = self.add_button(controls, "New card", lambda: self.open_card(new_card=True))
        self.edit_button = self.add_button(controls, "Edit card", self.edit_card)
        self.delete_button = self.add_button(controls, "Delete card", self.delete_card)
        self.refresh_button = self.add_button(controls, "Refresh", self.refresh)
        self.add_button(controls, "Close", self.close)
        self.edit_fields.setVisible(new_card)
        self.content.setVisible(not new_card)
        self.update_controls()
        if not new_card:
            self.refresh()

    @staticmethod
    def add_button(layout, text, slot):
        button = QtWidgets.QPushButton(text)
        button.clicked.connect(slot)
        layout.addWidget(button)
        return button

    def update_controls(self):
        busy = self.state.busy
        is_card = self.card is not None
        can_edit = self.services.allows((COMPONENT, ADD_CARD if self.new_card else EDIT_CARD))
        for widget, visible in (
                (self.new_button, self.card_id is None and not self.new_card
                 and self.services.allows((COMPONENT, ADD_CARD))),
                (self.edit_button, is_card and can_edit and self.edit_fields.isHidden()),
                (self.delete_button, is_card and self.services.allows((COMPONENT, DELETE_CARD))),
                (self.like_button, is_card and self.services.allows((COMPONENT, REACT))),
                (self.dislike_button, is_card and self.services.allows((COMPONENT, REACT))),
                (self.comment_fields, is_card and self.services.allows(
                    (COMPONENT, EDIT_COMMENT if self.comment_id is not None else COMMENT))
                 and (self.comment_id is None or any(
                     item["id"] == self.comment_id and item["ownedByCaller"] for item in self.card["comments"]))),
                (self.refresh_button, not self.new_card)):
            widget.setVisible(visible)
            widget.setEnabled(not busy)
        self.edit_fields.setEnabled(can_edit and not busy)

    def send(self, action, **fields):
        self.action = action
        self.status.setText("Working…")
        self.state.send(action, self.feed_id, **fields)

    def refresh(self):
        self.send(READ_FEED)

    def received(self, feed, error):
        self.status.setText(error)
        if error:
            return
        if self.action in (ADD_CARD, DELETE_CARD) or self.action == self.focus_action:
            self.accept()
            return
        if self.action == EDIT_CARD:
            self.edit_fields.hide()
        if self.action == COMMENT:
            self.comment_input.clear()
            self.comment_images.images.clear()
            self.comment_images.status.clear()
        if self.card_id is None:
            self.content.setHtml(feed_card_links(feed["cards"]))
        else:
            self.card = next((card for card in feed["cards"] if card["id"] == self.card_id), None)
            if self.card is None:
                self.content.setPlainText("This card is no longer available.")
                self.edit_fields.hide()
            else:
                self.render_card()
                if self.action == READ_FEED and self.focus_action == EDIT_CARD and self.edit_fields.isHidden():
                    self.edit_card()
                elif self.action == READ_FEED and self.focus_action == EDIT_COMMENT:
                    comment = next((item for item in self.card["comments"]
                                    if item["id"] == self.comment_id and item["ownedByCaller"]), None)
                    if comment is None:
                        self.status.setText("This comment is no longer available to edit.")
                    else:
                        self.comment_input.setPlainText(comment["body"])
                        self.comment_images.images.clear()
                        for index, image in enumerate(comment["images"], 1):
                            self.comment_images.add_image(image, f"Image {index}")
                        self.comment_input.setFocus()
                elif self.action == READ_FEED and self.focus_action == COMMENT:
                    self.comment_input.setFocus()
        self.update_controls()

    def render_card(self):
        scroll_bar = self.content.verticalScrollBar()
        scroll_position = scroll_bar.value()
        document = self.content.document()
        document.clear()
        card = self.card
        markup = FeedMarkup(document)
        controls = self.comment_reaction_links if self.services.allows((COMPONENT, REACT_COMMENT)) else None
        html = markup.card_body(card) + "<h3>Comments</h3>" + markup.comments(card, controls)
        document.setHtml(html)
        scroll_bar.setValue(scroll_position)
        self.like_button.setText(LIKE_ICON + (" Remove like" if card["reaction"] == "LIKE" else " Like"))
        self.dislike_button.setText(DISLIKE_ICON + (" Remove dislike" if card["reaction"] == "DISLIKE" else " Dislike"))

    def open_card_link(self, url):
        if url.scheme() == "subspace-feed-card" and url.path()[1:].isdigit():
            self.open_card(card_id=int(url.path()[1:]))
        elif (url.scheme() == "subspace-feed-comment-reaction" and self.card is not None
              and not self.state.busy and self.services.allows((COMPONENT, REACT_COMMENT))):
            comment_id, _, reaction = url.path().lstrip("/").partition("/")
            if comment_id.isascii() and comment_id.isdecimal() and reaction in ("like", "dislike"):
                comment = next((item for item in self.card["comments"] if str(item["id"]) == comment_id), None)
                if comment is not None:
                    self.send(REACT_COMMENT, cardId=self.card_id, commentId=comment["id"],
                              reaction=next_reaction(comment, reaction))

    @staticmethod
    def comment_reaction_links(comment):
        links = []
        for reaction, icon in REACTION_OPTIONS:
            label = reaction_label(reaction, comment["reaction"] == reaction.upper(), comment=True)
            links.append(f'<a href="subspace-feed-comment-reaction:/{comment["id"]}/{reaction}">{icon} {label}</a>')
        return "<p>" + " &nbsp; ".join(links) + "</p>"

    def open_card(self, **fields):
        editor = FeedEditor(self.session, self.controller, self.feed_id, self, **fields)
        editor.finished.connect(self.refresh)
        editor.show()

    def edit_card(self):
        self.title_input.setText(self.card["title"])
        self.body_input.setPlainText(self.card["body"])
        self.set_card_color(self.card.get("color"))
        self.card_images.images.clear()
        for index, image in enumerate(self.card["images"], 1):
            self.card_images.add_image(image, f"Image {index}")
        self.edit_fields.show()
        self.update_controls()

    def set_card_color(self, value):
        self.card_color, text = card_colors(value)
        self.color_button.setText(f"Choose color…  {self.card_color}")
        self.color_button.setStyleSheet(f"background-color: {self.card_color}; color: {text};")

    def choose_color(self):
        picker = CardColorPicker(self.card_color, self)
        try:
            if picker.exec() == QtWidgets.QDialog.DialogCode.Accepted:
                color = picker.selectedColor().name()
                self.set_card_color(color)
                picker.remember_color(color)
        finally:
            picker.deleteLater()

    def save_card(self):
        action = ADD_CARD if self.new_card else EDIT_CARD
        self.send(action, cardId=self.card_id or 0, title=self.title_input.text(),
                  body=self.body_input.toPlainText(), images=self.card_images.values(), color=self.card_color)

    def delete_card(self):
        if confirm_card_deletion(self):
            self.send(DELETE_CARD, cardId=self.card_id)

    def post_comment(self):
        self.send(EDIT_COMMENT if self.comment_id is not None else COMMENT, cardId=self.card_id,
                  commentId=self.comment_id or 0, body=self.comment_input.toPlainText(),
                  images=self.comment_images.values())

    def react(self, reaction):
        self.send(REACT, cardId=self.card_id, reaction=next_reaction(self.card, reaction))


def confirm_card_deletion(parent):
    return QtWidgets.QMessageBox.question(
        parent, "Delete feed card", "Delete this card and its images, comments, and reactions?"
    ) == QtWidgets.QMessageBox.StandardButton.Yes


class FeedMarkup:
    def __init__(self, document, load_image=None):
        self.document = document
        self.load_image = load_image or self.decode_image
        self.image_index = 0

    @staticmethod
    def decode_image(value):
        try:
            image = QtGui.QImage.fromData(base64.b64decode(value, validate=True), "PNG")
        except ValueError:
            image = QtGui.QImage()
        if image.isNull():
            logger.warning("Invalid image returned for Welcome feed")
            return image
        if image.width() > 420 or image.height() > 320:
            return image.scaled(420, 320, QtCore.Qt.AspectRatioMode.KeepAspectRatio,
                                QtCore.Qt.TransformationMode.SmoothTransformation)
        return image

    def images(self, values):
        parts = []
        for value in values:
            image = self.load_image(value)
            if image.isNull():
                parts.append("<p>Image could not be displayed.</p>")
                continue
            url = f"subspace-feed-image:/{self.image_index}"
            self.image_index += 1
            self.document.addResource(QtGui.QTextDocument.ResourceType.ImageResource, QtCore.QUrl(url), image)
            parts.append(f'<p><img src="{url}" alt="Feed attachment"></p>')
        return "".join(parts)

    def card_body(self, card):
        return (f"<h3>{escape(card['title'])}</h3><p>{author_and_timestamp(card)}</p>"
                f"<p>{plain_html(card['body'])}</p>{self.images(card['images'])}"
                + self.reaction_counts(card))

    @staticmethod
    def reaction_counts(item):
        return f"<p>{LIKE_ICON} {item['likes']} &nbsp; {DISLIKE_ICON} {item['dislikes']}</p>"

    def comments(self, card, controls=None):
        return "".join(f"<p><b>{author_and_timestamp(comment)}</b><br>"
                       f"{plain_html(comment['body'])}</p>{self.images(comment['images'])}"
                       + (self.reaction_counts(comment) if "likes" in comment else "")
                       + (controls(comment) if controls else "") for comment in card["comments"]) or "<p>No comments yet.</p>"


def feed_card_links(cards: list[dict]) -> str:
    if not cards:
        return "<p>No feed cards yet.</p>"
    return "".join(
        f'<p><b><a href="subspace-feed-card:/{card["id"]}">{escape(card["title"])}</a></b><br>'
        f'{author_and_timestamp(card)} · {card["likes"]} likes · {card["dislikes"]} dislikes'
        f' · {len(card["comments"])} comments</p>'
        for card in cards)
