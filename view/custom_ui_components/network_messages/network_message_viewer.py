# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from threading import Timer

from PyQt6 import QtWidgets, QtCore
from PyQt6.QtCore import pyqtSlot
from PyQt6.QtWidgets import QHBoxLayout, QWidget, QLabel, QVBoxLayout, QListWidgetItem, \
    QListWidget, QCheckBox, QLineEdit, QFileDialog

from tools.filter.message_filter import SearchFilter
from utils.about_dialog import add_about_menu
from utils.color_scheme import status_color
from tools.network_message_container import MessageWrapper
from view.custom_ui_components.network_messages.message_viewer_field_tab import FieldViewTab
from view.custom_ui_components.network_messages.message_viewer_raw_tab import RawViewTab
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout


class MessageListItem(QListWidgetItem):
    def __init__(self, wrapped_message):
        super().__init__()
        self._wrapped_message = wrapped_message
        direction = " -> "
        self.setForeground(status_color("attention"))
        if not wrapped_message.is_incoming:
            direction = " <- "
            self.setForeground(status_color("outgoing"))

        action = "[Action Missing]"
        if wrapped_message.parsed_message is not None and "targetAction" in wrapped_message.parsed_message:
            action = wrapped_message.parsed_message["targetAction"]
        self.setText("{0} {1} {2}: remote: {3} ".format(direction, action, wrapped_message.timestamp, wrapped_message.connected_system_name))

    @property
    def id(self) -> str:
        return self._wrapped_message.id

    @property
    def timestamp(self) -> str:
        return self._wrapped_message.timestamp

    @property
    def message(self) -> str:
        return self._wrapped_message.raw_message

    @property
    def wrapped_message(self) -> MessageWrapper:
        return self._wrapped_message

    @property
    def is_incoming(self) -> bool:
        return self._wrapped_message.is_incoming

    @property
    def is_outgoing(self) -> bool:
        return not self._wrapped_message.is_incoming


class NetworkMessageViewer(QtWidgets.QWidget):
    RAW_TAB = 0
    FIELDS_TAB = 1

    def __init__(self, message_container, skip_timer=False):

        super().__init__()
        self.__controller = None
        self.__container = message_container
        self._timer = None
        self.skip_timer = skip_timer
        self.search_filter = None

        self.setMinimumSize(1390, 800)
        self.setMaximumSize(1390, 800)
        self.setWindowTitle("Network Messages")
        self.last_selected_id = None

        dash_layout = QHBoxLayout()
        self.setLayout(dash_layout)
        self.about_action = add_about_menu(self, "SubSpace Network Messages",
                                           description="Inspects the requests and responses exchanged with servers.")
        dash_sidebar_layout = QVBoxLayout()
        dash_layout.addLayout(dash_sidebar_layout)
        side_layout = QVBoxLayout()
        dash_layout.addLayout(side_layout)

        search_text = QLineEdit()
        self.search_text = search_text
        search_text.setPlaceholderText(" Search Message Field Contents")
        search_text.setMinimumSize(200, 40)
        search_text.setMaximumSize(400, 40)
        dash_sidebar_layout.addWidget(search_text)
        search_text.editingFinished.connect(self.search_text_changed)

        message_list = QListWidget()
        self.message_list = message_list
        message_list.setMinimumSize(200, 50)
        message_list.setMaximumSize(400, 800)
        dash_sidebar_layout.addWidget(message_list)

        incoming_checkbox = QCheckBox()
        self.incoming_checkbox = incoming_checkbox
        incoming_checkbox.setText("Incoming Messages")
        dash_sidebar_layout.addWidget(incoming_checkbox)
        incoming_checkbox.clicked.connect(self.incoming_checkbox_clicked)

        outgoing_checkbox = QCheckBox()
        self.outgoing_checkbox = outgoing_checkbox
        outgoing_checkbox.setText("Outgoing Messages")
        dash_sidebar_layout.addWidget(outgoing_checkbox)
        outgoing_checkbox.clicked.connect(self.outgoing_checkbox_clicked)

        match_req_resp_checkbox = QCheckBox()
        self.match_req_resp_checkbox = match_req_resp_checkbox
        match_req_resp_checkbox.setText("Match Req/Resp")
        dash_sidebar_layout.addWidget(match_req_resp_checkbox)
        match_req_resp_checkbox.clicked.connect(self.match_checkbox_clicked)

        decode_checkbox = QCheckBox()
        self.decode_checkbox = decode_checkbox
        decode_checkbox.setText("Decode Fields")
        decode_checkbox.clicked.connect(self.decode_clicked)
        dash_sidebar_layout.addWidget(decode_checkbox)

        message_actions = ButtonFlowLayout()
        dash_sidebar_layout.addLayout(message_actions)
        export_button = QtWidgets.QPushButton(self)
        self.export_button = export_button
        export_button.setText("Export")
        message_actions.addWidget(export_button)
        export_button.clicked.connect(self.export_message)
        export_button.setEnabled(False)

        refresh_button = QtWidgets.QPushButton(self)
        self.refresh_button = refresh_button
        refresh_button.setText("Refresh")
        refresh_button.clicked.connect(self.refresh_clicked)
        message_actions.addWidget(refresh_button)

        footer_widget = QWidget(self)
        footer_widget.setMinimumSize(190, 40)
        dash_sidebar_layout.addWidget(footer_widget)
        footer_layout_layout = QHBoxLayout()
        footer_widget.setLayout(footer_layout_layout)

        self.tab_widget = QtWidgets.QTabWidget()
        self.tab_widget.setGeometry(QtCore.QRect(10, 20, 971, 1071))
        self.tab_widget.setLayoutDirection(QtCore.Qt.LayoutDirection.LeftToRight)
        self.tab_widget.setTabPosition(QtWidgets.QTabWidget.TabPosition.South)
        self.tab_widget.setTabShape(QtWidgets.QTabWidget.TabShape.Rounded)
        self.tab_widget.setObjectName("tab_widget")

        # instantiate tab widgets here
        RawViewTab(self.tab_widget)
        FieldViewTab(self.tab_widget)

        self.tab_widget.setCurrentIndex(0)
        side_layout.addWidget(self.tab_widget)

        button_bar_layout = QHBoxLayout()
        side_layout.addLayout(button_bar_layout)

        self.total_count_label = QLabel("Total: {0}".format(0), self)
        footer_layout_layout.addWidget(self.total_count_label)

        self.tab_widget.widget(NetworkMessageViewer.FIELDS_TAB).empty_fields_signal.connect(self.switch_to_raw_view)

        decode_checkbox.setChecked(self.tab_widget.widget(NetworkMessageViewer.FIELDS_TAB).decode_fields)
        message_list.currentItemChanged.connect(self.message_selection_changed)
        self.__container.network_messages_changed.connect(self.messages_changed)
        self.messages_changed()

    @pyqtSlot()
    def search_text_changed(self):
        if self.search_text.text() is None or len(self.search_text.text()) == 0:
            self.search_filter = None
        else:
            self.search_filter = SearchFilter().search_pattern(self.search_text.text())
        self.refresh_clicked()

    @pyqtSlot()
    def incoming_checkbox_clicked(self):
        if self.incoming_checkbox.isChecked():
            self.outgoing_checkbox.setChecked(False)
            self.match_req_resp_checkbox.setChecked(False)
        self.refresh_clicked()

    @pyqtSlot()
    def outgoing_checkbox_clicked(self):
        if self.outgoing_checkbox.isChecked():
            self.incoming_checkbox.setChecked(False)
            self.match_req_resp_checkbox.setChecked(False)
        self.refresh_clicked()

    @pyqtSlot()
    def match_checkbox_clicked(self):
        if self.match_req_resp_checkbox.isChecked():
            self.incoming_checkbox.setChecked(False)
            self.outgoing_checkbox.setChecked(False)
        self.refresh_clicked()

    @pyqtSlot()
    def export_message(self):
        filename = QFileDialog.getSaveFileName()
        with open(filename[0], 'w') as f:
            f.write(self.tab_widget.widget(NetworkMessageViewer.RAW_TAB).text_area.toPlainText())

    @pyqtSlot()
    def switch_to_raw_view(self):
        self.tab_widget.setCurrentIndex(NetworkMessageViewer.RAW_TAB)

    @pyqtSlot()
    def decode_clicked(self):
        self.tab_widget.widget(NetworkMessageViewer.FIELDS_TAB).decode_fields = self.decode_checkbox.isChecked()

    # todo -- convert this into a mapper where source and target fields are mapped and reflected to populate
    #  will map the response field to the UI widget.
    @pyqtSlot()
    def messages_changed(self):
        if not self.skip_timer:
            self._timer = Timer(15, self.__container.network_messages_changed.emit).start()
        self.refresh_messages()

    @pyqtSlot()
    def refresh_clicked(self):
        self.refresh_messages()

    def refresh_messages(self):
        if self.search_filter is not None:
            wrapped_messages = self.__container.search(self.search_filter)
        elif self.match_req_resp_checkbox.isChecked():
            wrapped_messages = self.__container.group("requestId")
        else:
            wrapped_messages = self.__container.get_messages()

        selected = self.message_list.currentItem()
        selected_id = selected.id if selected is not None else None
        with QtCore.QSignalBlocker(self.message_list):
            self.message_list.clear()
            for wrapped_message in wrapped_messages or []:
                if self.incoming_checkbox.isChecked() and not wrapped_message.is_incoming:
                    continue
                elif self.outgoing_checkbox.isChecked() and wrapped_message.is_incoming:
                    continue
                self.message_list.addItem(MessageListItem(wrapped_message))

            if self.last_selected_id is not None:
                row = next((i for i in range(self.message_list.count())
                            if self.message_list.item(i).id == self.last_selected_id), 0)
                self.message_list.setCurrentRow(row)
        current = self.message_list.currentItem()
        current_id = current.id if current is not None else None
        if current_id != selected_id or current is None:
            self.message_selection_changed()
        self.total_count_label.setText("Total: {0}".format(len(self.message_list), self))

    def message_selection_changed(self):
        if self.message_list.currentItem() is not None:
            self.last_selected_id = self.message_list.currentItem().id
            self.export_button.setEnabled(True)
        else:
            self.export_button.setEnabled(False)

        if self.message_list is None or len(self.message_list) == 0 or self.message_list.currentItem() is None:
            self.tab_widget.widget(NetworkMessageViewer.RAW_TAB).text_area.clear()
            self.tab_widget.widget(NetworkMessageViewer.FIELDS_TAB).clear()
            return

        self.tab_widget.widget(NetworkMessageViewer.RAW_TAB).text_area.setPlainText(self.message_list.currentItem().message)
        self.tab_widget.widget(NetworkMessageViewer.FIELDS_TAB).try_parse_message(self.message_list.currentItem().wrapped_message)
