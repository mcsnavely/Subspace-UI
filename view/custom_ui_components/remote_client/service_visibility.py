# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import logging

from PyQt6 import QtCore, QtWidgets

from utils.button_visibility import install_button_visibility


logger = logging.getLogger(__name__)


class ServiceVisibility(QtCore.QObject):
    changed = QtCore.pyqtSignal()

    def __init__(self, model, parent):
        super().__init__(parent)
        install_button_visibility(QtWidgets.QApplication.instance())
        self._model = model
        self._bindings = {}
        self._actions = frozenset()
        model.available_services_model_changed.connect(self.refresh)
        self.refresh()

    def allows(self, *services: tuple[str, str]) -> bool:
        return all(service in self._actions for service in services)

    def bind(self, widget: QtWidgets.QWidget, *services: tuple[str, str]) -> None:
        requirements = self._bindings.get(widget, ()) + services
        self._bindings[widget] = requirements
        widget.setProperty("serviceAvailable", self.allows(*requirements))

    @QtCore.pyqtSlot()
    def refresh(self) -> None:
        self._actions = frozenset(
            (service["componentName"], service["targetAction"])
            for service in self._model.contents.get("availableServices", []))
        for widget, services in self._bindings.items():
            widget.setProperty("serviceAvailable", self.allows(*services))
        logger.debug("Updated client service visibility: %d actions, %d controls",
                     len(self._actions), len(self._bindings))
        self.changed.emit()
