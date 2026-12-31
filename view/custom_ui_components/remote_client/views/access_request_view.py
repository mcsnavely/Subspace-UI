# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6.QtCore import QRegularExpression, pyqtSlot, Qt
from PyQt6.QtGui import QRegularExpressionValidator
from PyQt6.QtWidgets import QVBoxLayout, QFormLayout, QPushButton, QLineEdit, QPlainTextEdit, QLayout, QLabel

from controller.access_request_controller import AccessRequestController
from controller.client_controller import ClientController
from controller.services.session.session_factory import SessionFactory
from view.custom_ui_components.remote_client.views.base_view import BaseView
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout


class AccessRequestView(BaseView):
    def __init__(self, session_id: str, access_request_controller: AccessRequestController,
                 client_controller: ClientController):
        super().__init__(session_id, client_controller)

        self.__form_data = None
        self.form_fields = None

        self.access_request_form = None
        self._access_request_controller = access_request_controller

        session = SessionFactory.instance().get_session(session_id)
        access_request_controller.register_session(session)
        session.registration_form_model.registration_form_received.connect(self.registration_form_received)

        window_layout = QVBoxLayout()
        self.form_layout = QFormLayout()
        self.form_layout.setFormAlignment(Qt.AlignmentFlag.AlignCenter)
        window_layout.addLayout(self.form_layout)
        self.error_label = QLabel(self)
        self.error_label.setWordWrap(True)
        self.error_label.setTextFormat(Qt.TextFormat.PlainText)
        window_layout.addWidget(self.error_label)
        self.setLayout(window_layout)

        button_layout = ButtonFlowLayout()
        window_layout.addLayout(button_layout)

        self.submit_button = QPushButton(self)
        self.submit_button.setText("Submit")
        button_layout.addWidget(self.submit_button)
        self.submit_button.clicked.connect(self.submit_form)

        self.reset_button = QPushButton(self)
        self.reset_button.setText("Reset")
        button_layout.addWidget(self.reset_button)
        self.reset_button.clicked.connect(self.reset)

        session.registration_form_model.registration_status_changed.connect(self.received_response)
        self.setMinimumSize(200, 200)

    def registration_form_received(self):
        session = SessionFactory.instance().get_session(self._session_id)
        form_dict = session.registration_form_model.contents
        self.__form_data = form_dict
        self.form_fields = None
        self.populate_form()

    def populate_form(self):
        self.form_fields = []
        self.clearLayout(self.form_layout)

        for row in (self.__form_data or {}).get("fields", []):
            if row["type"] == 1 or row["type"] == 3 or row["type"] == 4 or row["type"] == 5:  # string input
                form_input = QLineEdit(self)
                form_input.setText(row["value"])
                self.form_layout.addRow(row["name"], form_input)
                self.form_fields.append(form_input)
                if row["pattern"] is not None and len(row["pattern"]) > 0:
                    validator = QRegularExpressionValidator(QRegularExpression(row["pattern"]), form_input)
                    form_input.setValidator(validator)
            elif row["type"] == 2:  # test area
                form_input = QPlainTextEdit(self)
                form_input.setPlainText(row["value"])
                self.form_layout.addRow(row["name"], form_input)
                self.form_fields.append(form_input)

    def clearLayout(self, layout: QLayout):
        """
        Args:
            layout (QLayout): The layout to clear
        """
        if layout is not None:
            while layout.count():
                item = layout.takeAt(0)
                if item is not None:
                    layout.removeItem(item)

    def reset(self):
        self.error_label.clear()
        for qle in self.form_fields:
            if isinstance(qle, QLineEdit):
                qle.setText("")
            elif isinstance(qle, QPlainTextEdit):
                qle.setPlainText("")

    def submit_form(self):
        self.error_label.clear()
        form_name_values = []
        i = 0

        for field in self.form_fields:
            if isinstance(field, QLineEdit):
                form_name_values.append(
                    (self.__form_data["fields"][i]["name"], field.text(), self.__form_data["fields"][i]["type"],
                     self.__form_data["fields"][i]["pattern"]))
            elif isinstance(field, QPlainTextEdit):
                form_name_values.append(
                    (self.__form_data["fields"][i]["name"], field.toPlainText(), self.__form_data["fields"][i]["type"],
                     self.__form_data["fields"][i]["pattern"]))
            i += 1
        self._access_request_controller.submit_access_request(self._session_id, form_name_values)

    @pyqtSlot()
    def received_response(self):
        session = SessionFactory.instance().get_session(self._session_id)
        if session.registration_form_model.is_accepted:
            self.setVisible(False)
        else:
            error_message = str(session.registration_form_model.error_message)
            self.error_label.setText(error_message)
            i = 0

            for field_data in self.__form_data["fields"]:
                if error_message.find(field_data["name"]) > -1:
                    self.form_fields[i].setFocus()
                    break
                i += 1

    def showEvent(self, event):
        self._access_request_controller.request_access(self._session_id)

# well this is interesting.  This is the 2nd call to connect.  It seems only the first is honored, as the callback only
# goes to main control bar, which creates the form as a popup window and displays it.  I somehow need to untangle and
# get the separate listeners to work.  Also, the controller will need to keep the forms separate for each remote system.

# Hmmm... maybe the RemoteSession object should be the response listener?  this would keep everything separate naturally.
# ALL NETWORK COMMS AND LISTENERS MUST GO THROUGH THE REMOTE SESSION.  THIS WILL KEEP THINGS SEPARATE NICELY.
# I WILL NEED TO FIGURE OUT A GOOD WAY TO PASS THE SESSION TO THE CONTROLLERS AND SERVICES, ETC.

# ideas for session serving:
# - use a static factory to create and store sessions.  Lookup could be done via session id.
#   The session_id would need to be passed for all requests.  Still need a way to pass that.

# [X] create factory
# [X] replace session constructor calls with factory create session calls
# [X] force all network calls to go through the network attached to the session object (search for network_service.send_bytes()
