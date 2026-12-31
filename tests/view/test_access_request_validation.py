# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PyQt6.QtCore import Qt

from controller.access_request_controller import AccessRequestController
from controller.services.session.session_factory import SessionFactory
from model.registration_form_model import RegistrationFormModel
from view.custom_ui_components.remote_client.views.access_request_view import AccessRequestView


@pytest.fixture
def registration_session(monkeypatch):
    session = SimpleNamespace(id="registration", registration_form_model=RegistrationFormModel(), network=Mock())
    factory = Mock()
    factory.get_session.return_value = session
    monkeypatch.setattr(SessionFactory, "instance", lambda: factory)
    return session


@pytest.mark.parametrize("encoded", [True, False])
def test_registration_controller_returns_readable_error(registration_session, encoded):
    controller = AccessRequestController(Mock())
    error = "First Name / Last Name: this user name already exists."
    payload = base64.b64encode(error.encode()).decode() if encoded else error
    controller.received_access_request_form_response(json.dumps({
        "requestId": registration_session.id, "responseCode": "BAD_REQUEST", "payload": payload,
    }).encode())
    assert registration_session.registration_form_model.error_message == error
    assert registration_session.registration_form_model.is_accepted is False


def test_registration_success_clears_previous_error(registration_session):
    controller = AccessRequestController(Mock())
    registration_session.registration_form_model.error_message = "Previous error"
    controller.received_access_request_form_response(json.dumps({
        "requestId": registration_session.id, "responseCode": "OK", "payload": "",
    }).encode())
    assert registration_session.registration_form_model.is_accepted is True
    assert registration_session.registration_form_model.error_message is None


@pytest.mark.parametrize("success", [True, False])
def test_admin_user_save_reports_failure_and_refreshes_only_on_success(success):
    from controller.admin_controller import AdminController
    from utils.utilities import encode

    service = Mock()
    controller = AdminController(service, files_service=Mock(ACTIONS=[]))
    responses = []
    controller.user_save_completed.connect(lambda *args: responses.append(args))
    controller.get_users_when_updated(json.dumps({
        "responseCode": "OK" if success else "BAD_REQUEST",
        "payload": encode("This user name already exists."),
    }))
    assert responses == [(success, "" if success else "This user name already exists.")]
    assert service.request_properties_by_group.call_count == int(success)


def test_access_form_displays_error_and_allows_correction(qtbot, registration_session):
    controller = Mock()
    view = AccessRequestView(registration_session.id, controller, Mock())
    qtbot.addWidget(view)
    registration_session.registration_form_model.contents = {"fields": [
        {"name": name, "value": value, "type": 1, "pattern": ""}
        for name, value in (("First Name", "Ada"), ("Last Name", "Lovelace"), ("eMail Address", "ada@example.com"))
    ]}
    view.show()
    error = "First Name / Last Name: this user name already exists. Choose a different name."
    registration_session.registration_form_model.error_message = error
    registration_session.registration_form_model.is_accepted = False
    assert view.isVisible()
    assert view.error_label.text() == error
    assert view.error_label.textFormat() == Qt.TextFormat.PlainText
    assert [field.text() for field in view.form_fields] == ["Ada", "Lovelace", "ada@example.com"]
    view.form_fields[0].setText("Augusta")
    qtbot.mouseClick(view.submit_button, Qt.MouseButton.LeftButton)
    assert view.error_label.text() == ""
    assert controller.submit_access_request.call_args.args[1][0][1] == "Augusta"
    view.reset()
    assert all(field.text() == "" for field in view.form_fields)
    registration_session.registration_form_model.is_accepted = True
    assert not view.isVisible()
