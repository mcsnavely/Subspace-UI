# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtCore, QtWidgets

from model.available_services_model import AvailableServicesModel
from view.custom_ui_components.remote_client.service_visibility import ServiceVisibility


def test_services_hide_until_received_and_require_exact_component_action_pairs(qtbot):
    parent = QtWidgets.QWidget()
    qtbot.addWidget(parent)
    layout = QtWidgets.QHBoxLayout(parent)
    action = QtWidgets.QPushButton("Send", parent)
    local_action = QtWidgets.QPushButton("Local action", parent)
    layout.addWidget(action)
    layout.addWidget(local_action)
    model = AvailableServicesModel()
    visibility = ServiceVisibility(model, parent)
    visibility.bind(action, ("ChatComponent", "SEND_MESSAGE"))
    visibility.bind(action, ("AdminComponent", "GET_ALL_USERS"))
    parent.show()
    assert action.isHidden()
    assert local_action.isVisible()
    action.show()
    action.setEnabled(False)
    action.setEnabled(True)
    assert action.isHidden()

    model.contents = {"availableServices": [
        {"componentName": "OtherComponent", "targetAction": "SEND_MESSAGE"},
        {"componentName": "AdminComponent", "targetAction": "GET_ALL_USERS"},
    ]}
    qtbot.waitUntil(lambda: visibility.allows(("AdminComponent", "GET_ALL_USERS")))
    assert action.isHidden()
    model.contents = {"availableServices": [
        {"componentName": "ChatComponent", "targetAction": "SEND_MESSAGE"},
        {"componentName": "AdminComponent", "targetAction": "GET_ALL_USERS"},
    ]}
    qtbot.waitUntil(action.isVisible)
    model.contents = {"availableServices": []}
    qtbot.waitUntil(action.isHidden)
    assert local_action.isVisible()


def test_services_preserve_disabled_and_conditionally_hidden_controls(qtbot):
    parent = QtWidgets.QWidget()
    qtbot.addWidget(parent)
    model = AvailableServicesModel()
    visibility = ServiceVisibility(model, parent)
    disabled = QtWidgets.QPushButton("Selected action", parent)
    disabled.setEnabled(False)
    conditional = QtWidgets.QPushButton("Invitation action", parent)
    conditional.hide()
    editor = QtWidgets.QLineEdit(parent)
    for widget in (disabled, conditional, editor):
        visibility.bind(widget, ("ChatComponent", "SEND_MESSAGE"))
    parent.show()
    assert editor.isHidden()
    model.contents = {"availableServices": [
        {"componentName": "ChatComponent", "targetAction": "SEND_MESSAGE"},
    ]}
    qtbot.waitUntil(editor.isVisible)
    assert disabled.isHidden()
    assert conditional.isHidden()
    disabled.setEnabled(True)
    qtbot.waitUntil(disabled.isVisible)
    conditional.show()
    assert conditional.isVisible()
    model.contents = {}
    qtbot.waitUntil(editor.isHidden)
    assert disabled.isHidden()
    assert conditional.isHidden()
    parent.setProperty("unrelatedProperty", True)
    QtWidgets.QApplication.sendEvent(disabled, QtCore.QEvent(QtCore.QEvent.Type.User))
