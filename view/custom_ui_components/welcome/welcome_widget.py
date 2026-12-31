# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import re
from html import escape
from uuid import uuid4

from PyQt6 import QtWidgets, QtGui, QtCore
from PyQt6.QtCore import pyqtSlot
from PyQt6.QtWidgets import QTextBrowser

from controller.data_transfer_objects.welcome_model import FEED_CONTENT_TYPE
from controller.services.session.session_factory import SessionFactory
from controller.welcome_controller import WelcomeController
from utils.welcome_html_layout import welcome_layout_html
from utils.welcome_placeholders import image_bytes
from view.custom_ui_components.custom_ui_controls.compact_layout import compact_layout
from view.custom_ui_components.remote_client.service_visibility import ServiceVisibility
from view.custom_ui_components.welcome.feed_editor import (
    ADD_CARD, COMMENT, COMPONENT, DELETE_CARD, DELETE_COMMENT, EDIT_CARD, EDIT_COMMENT,
    READ_FEED, REACT, REACT_COMMENT, REACTION_OPTIONS, FeedEditor, FeedMarkup, FeedRequestState,
    card_colors, confirm_card_deletion, next_reaction, reaction_label,
)
from view.custom_ui_components.welcome.web_links import open_web_link


INLINE_IMAGE = re.compile(
    r"""(src\s*=\s*["'])(data:image/[\w.+-]+;base64,[^"']+)(["'])""", re.IGNORECASE)
FEED_MARKER = "<!-- subspace-welcome-feed -->"


def is_feed(asset):
    return getattr(asset, "content_type", None) == FEED_CONTENT_TYPE


def prepare_welcome(assets):
    images = {}
    sources = {}

    def replace(match):
        source = match.group(2)
        if source not in sources:
            data = QtCore.QByteArray(image_bytes(source))
            buffer = QtCore.QBuffer(data)
            buffer.open(QtCore.QIODevice.OpenModeFlag.ReadOnly)
            reader = QtGui.QImageReader(buffer)
            size = reader.size()
            if size.isValid() and (size.width() > 1600 or size.height() > 1200):
                reader.setScaledSize(size.scaled(1600, 1200, QtCore.Qt.AspectRatioMode.KeepAspectRatio))
            image = reader.read()
            if image.isNull():
                raise ValueError("Unable to render welcome image: " + reader.errorString())
            url = f"subspace-welcome:/image-{len(images)}"
            sources[source] = url
            images[url] = image
        return match.group(1) + sources[source] + match.group(3)

    content = "".join(FEED_MARKER if is_feed(asset) else welcome_layout_html(asset.content)
                      for asset in sorted(assets, key=lambda asset: asset.sequence))
    return INLINE_IMAGE.sub(replace, content), images


class WelcomeRenderWorker(QtCore.QThread):
    prepared = QtCore.pyqtSignal(object)
    failed = QtCore.pyqtSignal(str)

    def __init__(self, assets, parent):
        super().__init__(parent)
        self.assets = assets

    def run(self):
        try:
            self.prepared.emit(prepare_welcome(self.assets))
        except (ValueError, TypeError, RuntimeError) as error:
            self.failed.emit(str(error))


"""
A handy tool to use is figlet.  brew install figlet, if you don't have already.  Figlet -f bulbhead "message" 
Fonts can be found here:  ls -al /usr/local/share/figlet/fonts/
"""


class WelcomeWidget(QtWidgets.QWidget):

    def __init__(self, session_id: str, welcome_controller: WelcomeController, parent):
        super().__init__(parent=parent)
        self.__session_id = session_id
        self.__welcome_controller = welcome_controller
        self.render_worker = None
        self.pending_assets = None
        self.__saved_scroll_position = 0
        self.feed_id = None
        self.feed = None
        self.feed_error = ""
        self.feed_state = None
        self.prepared_content = None
        self.feed_services = None
        self.expanded_comments = set()
        self.feed_images = {}
        self.feed_links = {}
        self.feed_link_key = uuid4().hex

        self.remote_content_window = QTextBrowser(self)
        self.remote_content_window.setOpenLinks(False)
        self.remote_content_window.anchorClicked.connect(self.open_welcome_link)
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.remote_content_window)
        compact_layout(self)

        session = SessionFactory.instance().get_session(session_id)
        welcome_controller.register_session(session)
        session.remote_system_connected.connect(self.reset_scroll_position)
        session.welcome_asset_model.welcome_asset_model_changed.connect(self.welcome_assets_changed)
        QtWidgets.QApplication.instance().aboutToQuit.connect(self.wait_for_render)

    @pyqtSlot()
    def reset_scroll_position(self):
        self.__saved_scroll_position = 0
        self.remote_content_window.verticalScrollBar().setValue(0)

    @pyqtSlot()
    def welcome_assets_changed(self):
        session = SessionFactory.instance().get_session(self.__session_id)
        if session is None:
            return
        self.pending_assets = session.welcome_asset_model.contents
        if self.render_worker is None:
            self.start_render()

    def start_render(self):
        assets = self.pending_assets
        self.pending_assets = None
        feed_id = next((int(asset.id) for asset in assets if is_feed(asset)), None)
        if feed_id != self.feed_id:
            self.feed_id = feed_id
            self.feed = None
            self.feed_error = ""
            self.expanded_comments.clear()
            self.feed_images.clear()
            if self.feed_state is not None:
                self.feed_state.cancel()
        if feed_id is not None:
            self.refresh_feed()
        if not any(INLINE_IMAGE.search(asset.content) for asset in assets):
            self.show_prepared(prepare_welcome(assets))
            return
        worker = WelcomeRenderWorker(assets, self)
        self.render_worker = worker
        worker.prepared.connect(self.show_prepared)
        worker.failed.connect(self.render_failed)
        worker.finished.connect(self.render_finished)
        worker.start()

    def show_prepared(self, prepared):
        if self.pending_assets is not None:
            return
        self.prepared_content = prepared
        content, images = prepared
        scroll_bar = self.remote_content_window.verticalScrollBar()
        self.__saved_scroll_position = scroll_bar.value()
        document = QtGui.QTextDocument(self.remote_content_window)
        for url, image in images.items():
            document.addResource(QtGui.QTextDocument.ResourceType.ImageResource, QtCore.QUrl(url), image)
        self.feed_links.clear()
        if self.feed_id is not None and FEED_MARKER in content:
            content = content.replace(FEED_MARKER, self.feed_html(document), 1)
        self.remote_content_window.setDocument(document)
        self.remote_content_window.setText(content)
        QtCore.QTimer.singleShot(0, lambda: scroll_bar.setValue(self.__saved_scroll_position))

    def refresh_feed(self):
        if self.feed_id is None:
            return
        if self.feed_state is None:
            session = SessionFactory.instance().get_session(self.__session_id)
            self.feed_services = ServiceVisibility(session.available_services_model, self)
            self.feed_services.changed.connect(self.refresh_feed_render)
            self.feed_state = FeedRequestState(self.__session_id, self.__welcome_controller, self)
            self.feed_state.completed.connect(self.feed_loaded)
        if not self.feed_state.busy:
            self.feed_state.send(READ_FEED, self.feed_id)

    def feed_loaded(self, feed, error):
        if not error:
            self.feed = feed
            cards = feed["cards"]
            self.expanded_comments.intersection_update(card["id"] for card in cards)
            images = {value for card in cards for item in (card, *card["comments"]) for value in item["images"]}
            self.feed_images = {value: image for value, image in self.feed_images.items() if value in images}
        self.feed_error = error
        self.refresh_feed_render()

    def refresh_feed_render(self):
        if self.prepared_content is not None and self.render_worker is None:
            self.show_prepared(self.prepared_content)

    def feed_button(self, document, text, action, card_id=None, *, active=False, icon=None, comment_id=None):
        path = f"/{self.feed_link_key}/{len(self.feed_links)}"
        self.feed_links[path] = (action, card_id, comment_id)
        fill = ("#8a2735", "#551422") if action in ("delete", "remove-comment") else (
            ("#165781", "#10314e") if active else ("#286ba2", "#174979"))
        font = self.remote_content_window.font()
        font.setBold(True)
        label = icon or text
        metrics = QtGui.QFontMetrics(font)
        width, height = max(34, metrics.horizontalAdvance(label) + 22), max(28, metrics.height() + 8)
        scale = self.devicePixelRatioF()
        image = QtGui.QImage(round(width * scale), round(height * scale), QtGui.QImage.Format.Format_ARGB32_Premultiplied)
        image.setDevicePixelRatio(scale)
        image.fill(QtCore.Qt.GlobalColor.transparent)
        painter = QtGui.QPainter(image)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        rect = QtCore.QRectF(1, 1, width - 2, height - 2)
        gradient = QtGui.QLinearGradient(0, 0, 0, height)
        gradient.setColorAt(0, QtGui.QColor(fill[0]))
        gradient.setColorAt(1, QtGui.QColor(fill[1]))
        painter.setBrush(gradient)
        painter.setPen(QtGui.QColor("#8fc1e4" if active else fill[1]))
        painter.drawRoundedRect(rect, height / 2, height / 2)
        painter.setPen(QtCore.Qt.GlobalColor.white)
        painter.setFont(font)
        painter.drawText(rect, int(QtCore.Qt.AlignmentFlag.AlignCenter), label)
        painter.end()
        source = f"subspace-feed-button:{path}"
        document.addResource(QtGui.QTextDocument.ResourceType.ImageResource, QtCore.QUrl(source), image)
        return (f'<a href="subspace-feed:{path}" title="{escape(text)}"><img src="{source}" '
                f'alt="{escape(text)}" width="{width}" height="{height}"></a>')

    def feed_html(self, document):
        def button(*args, **kwargs):
            return self.feed_button(document, *args, **kwargs)

        def allows(action):
            return self.feed_services.allows((COMPONENT, action))
        controls = [button("Refresh feed", "refresh")]
        if allows(ADD_CARD):
            controls.extend((button("New card", "new"), button("Manage feed", "manage")))
        parts = ["<h2>Welcome Feed</h2>", "<p>" + " &nbsp; ".join(controls) + "</p>"]
        if self.feed_error:
            parts.append(f"<p>{escape(self.feed_error)}</p>")
        if self.feed is None:
            if not self.feed_error:
                parts.append("<p>Loading feed…</p>")
            return "".join(parts)
        if not self.feed["cards"]:
            parts.append("<p>No feed cards yet.</p>")
        markup = FeedMarkup(document, self.feed_image)
        for card in self.feed["cards"]:
            card_id = card["id"]
            expanded = card_id in self.expanded_comments
            labels = "Hide comments" if expanded else f'Show comments ({len(card["comments"])})'
            actions = [button(labels, "toggle", card_id, active=expanded)]
            if allows(REACT):
                for reaction, icon in REACTION_OPTIONS:
                    selected = card["reaction"] == reaction.upper()
                    title = reaction_label(reaction, selected)
                    actions.append(button(title, reaction, card_id, active=selected, icon=icon))
            for label, action, permission in (("Edit card", "edit", EDIT_CARD), ("Delete card", "delete", DELETE_CARD)):
                if allows(permission):
                    actions.append(button(label, action, card_id))
            background, foreground = card_colors(card.get("color"))
            parts.extend((f'<table width="100%" cellspacing="0" cellpadding="14">'
                          f'<tr><td style="background-color:{background}; color:{foreground}">',
                          markup.card_body(card), "<p>" + " &nbsp; ".join(actions) + "</p>"))
            if expanded:
                parts.append("<hr><h4>Comments</h4>")
                if allows(COMMENT):
                    parts.append(f'<p>{button("Add comment", "comment", card_id, icon="+")}</p>')
                parts.append(markup.comments(card, lambda comment: self.comment_controls(document, card_id, comment)))
            parts.append("</td></tr></table><p></p>")
        return "".join(parts)

    def comment_controls(self, document, card_id, comment):
        owned = comment["ownedByCaller"]
        controls = []
        if self.feed_services.allows((COMPONENT, REACT_COMMENT)):
            for reaction, icon in REACTION_OPTIONS:
                selected = comment["reaction"] == reaction.upper()
                label = reaction_label(reaction, selected, comment=True)
                controls.append(self.feed_button(document, label, reaction, card_id, active=selected,
                                                 icon=icon, comment_id=comment["id"]))
        if owned and self.feed_services.allows((COMPONENT, EDIT_COMMENT)):
            controls.append(self.feed_button(document, "Edit comment", "edit-comment", card_id,
                                             comment_id=comment["id"], icon="\u270e"))
        if (owned or self.feed_services.allows((COMPONENT, DELETE_CARD))) and self.feed_services.allows(
                (COMPONENT, DELETE_COMMENT)):
            controls.append(self.feed_button(document, "Remove comment", "remove-comment", card_id,
                                             comment_id=comment["id"], icon="\u2212"))
        return "<p>" + " &nbsp; ".join(controls) + "</p>" if controls else ""

    def feed_image(self, value):
        if value not in self.feed_images:
            self.feed_images[value] = FeedMarkup.decode_image(value)
        return self.feed_images[value]

    def open_welcome_link(self, url):
        if url.scheme() == "subspace-feed":
            self.open_feed_link(url)
        elif not open_web_link(url, self.remote_content_window) and not url.path() and url.hasFragment():
            self.remote_content_window.scrollToAnchor(url.fragment())

    def open_feed_link(self, url):
        if self.feed_id is None or url.scheme() != "subspace-feed":
            return
        link = self.feed_links.get(url.path())
        if link is None:
            return
        action, card_id, comment_id = link
        if action == "toggle":
            self.expanded_comments.symmetric_difference_update({card_id})
            self.refresh_feed_render()
        elif self.feed_state.busy:
            return
        elif action == "refresh":
            self.refresh_feed()
        elif action in ("like", "dislike"):
            card = next(card for card in self.feed["cards"] if card["id"] == card_id)
            if comment_id is None:
                self.feed_state.send(REACT, self.feed_id, cardId=card_id, reaction=next_reaction(card, action))
            else:
                comment = next(comment for comment in card["comments"] if comment["id"] == comment_id)
                self.feed_state.send(REACT_COMMENT, self.feed_id, cardId=card_id, commentId=comment_id,
                                     reaction=next_reaction(comment, action))
        elif action == "delete":
            feed_id = self.feed_id
            if confirm_card_deletion(self) and self.feed_id == feed_id and not self.feed_state.busy:
                self.feed_state.send(DELETE_CARD, feed_id, cardId=card_id)
        elif action == "remove-comment":
            feed_id = self.feed_id
            answer = QtWidgets.QMessageBox.question(self, "Remove comment", "Remove this comment and its images?")
            if answer == QtWidgets.QMessageBox.StandardButton.Yes and self.feed_id == feed_id and not self.feed_state.busy:
                self.feed_state.send(DELETE_COMMENT, feed_id, cardId=card_id, commentId=comment_id)
        else:
            self.open_feed_editor(action, card_id, comment_id)

    def open_feed_editor(self, action, card_id, comment_id):
        session = SessionFactory.instance().get_session(self.__session_id)
        focus_action = {"edit": EDIT_CARD, "comment": COMMENT, "edit-comment": EDIT_COMMENT}.get(action)
        editor = FeedEditor(session, self.__welcome_controller, self.feed_id, self, card_id=card_id,
                            new_card=action == "new", focus_action=focus_action, comment_id=comment_id)
        if action == "comment":
            editor.accepted.connect(lambda: self.expanded_comments.add(card_id))
        editor.finished.connect(self.refresh_feed)
        editor.show()

    def render_failed(self, error):
        self.prepared_content = None
        message = "Unable to render welcome content: " + error
        self.remote_content_window.setPlainText(message)

    def render_finished(self):
        self.render_worker.deleteLater()
        self.render_worker = None
        if self.pending_assets is not None:
            self.start_render()

    def wait_for_render(self):
        if self.render_worker is not None:
            self.render_worker.wait()

    def showEvent(self, event):
        super().showEvent(event)
        try:
            self.__welcome_controller.get_all_welcome_assets(self.__session_id)
        except (OSError, RuntimeError) as error:
            message = "Unable to load welcome content: {}".format(error)
            self.remote_content_window.setPlainText(message)
