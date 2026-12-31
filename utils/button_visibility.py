# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from weakref import WeakKeyDictionary

from PyQt6 import QtCore, QtWidgets, sip


# Stored on the widget because Qt-created buttons (e.g. QDialogButtonBox) have transient
# Python wrappers that would drop out of a weak-keyed Python cache.
RESTORE_PROPERTY = "_restoreWhenEnabled"


def is_action_button(widget):
    # Disabled checkboxes and radio buttons still display values on read-only screens.
    return isinstance(widget, QtWidgets.QAbstractButton) and not isinstance(
        widget, (QtWidgets.QCheckBox, QtWidgets.QRadioButton))


class EnabledButtonVisibility(QtCore.QObject):
    def __init__(self, app):
        super().__init__(app)
        self._updating = False
        self._grids = WeakKeyDictionary()
        self._reflow_timer = QtCore.QTimer(self)
        self._reflow_timer.setSingleShot(True)
        self._reflow_timer.timeout.connect(self._reflow_buttons)
        app.installEventFilter(self)

    def eventFilter(self, widget, event):
        if self._updating or not isinstance(widget, QtWidgets.QWidget):
            return False
        event_type = event.type()
        if event_type == QtCore.QEvent.Type.DynamicPropertyChange:
            if event.propertyName() != b"serviceAvailable":
                return False
        elif event_type not in (QtCore.QEvent.Type.EnabledChange, QtCore.QEvent.Type.Show,
                                QtCore.QEvent.Type.ShowToParent, QtCore.QEvent.Type.Hide,
                                QtCore.QEvent.Type.HideToParent, QtCore.QEvent.Type.Polish):
            return False
        service_available = widget.property("serviceAvailable")
        if not is_action_button(widget) and service_available is None:
            return False
        self._reflow_timer.start(0)
        policy = widget.sizePolicy()
        if policy.retainSizeWhenHidden():
            policy.setRetainSizeWhenHidden(False)
            widget.setSizePolicy(policy)
        self._updating = True
        try:
            if service_available is False or (is_action_button(widget) and not widget.isEnabled()):
                if widget.property(RESTORE_PROPERTY) is None:
                    widget.setProperty(RESTORE_PROPERTY, (
                        not widget.isHidden()
                        or not widget.testAttribute(QtCore.Qt.WidgetAttribute.WA_WState_ExplicitShowHide)))
                if event_type in (QtCore.QEvent.Type.Show, QtCore.QEvent.Type.ShowToParent):
                    widget.setProperty(RESTORE_PROPERTY, True)
                widget.hide()
            elif widget.property(RESTORE_PROPERTY) is not None:
                restore = widget.property(RESTORE_PROPERTY)
                widget.setProperty(RESTORE_PROPERTY, None)
                if restore:
                    widget.show()
        finally:
            self._updating = False
        return False

    def _reflow_buttons(self):
        app = QtWidgets.QApplication.instance()
        visited = set()
        for parent in app.allWidgets():
            for layout in parent.findChildren(QtWidgets.QGridLayout):
                if layout in visited:
                    continue
                visited.add(layout)
                items = [layout.itemAt(index) for index in range(layout.count())]
                if not items or any(not is_action_button(item.widget()) for item in items):
                    continue
                positions = [layout.getItemPosition(index) for index in range(layout.count())]
                if any(row_span != 1 or column_span != 1
                       for _, _, row_span, column_span in positions):
                    continue
                if layout not in self._grids:
                    ordered = sorted(zip(positions, items), key=lambda entry: entry[0][:2])
                    self._grids[layout] = (
                        max(position[1] for position in positions) + 1,
                        [(item.widget(), item.alignment()) for _, item in ordered])
                columns, buttons = self._grids[layout]
                current = {item.widget() for item in items}
                buttons[:] = [(button, alignment) for button, alignment in buttons
                              if not sip.isdeleted(button) and button in current]
                known = {button for button, _ in buttons}
                buttons.extend((item.widget(), item.alignment()) for item in items
                               if item.widget() not in known)
                visible = [(button, alignment) for button, alignment in buttons if not button.isHidden()]
                hidden = [(button, alignment) for button, alignment in buttons if button.isHidden()]
                desired = visible + hidden
                if all(layout.getItemPosition(layout.indexOf(button))[:2] ==
                       (index // columns, index % columns)
                       for index, (button, _) in enumerate(desired)):
                    continue
                for button, _ in buttons:
                    layout.removeWidget(button)
                for index, (button, alignment) in enumerate(desired):
                    layout.addWidget(button, index // columns, index % columns, alignment)
                layout.invalidate()


def install_button_visibility(app):
    if not hasattr(app, "_enabled_button_visibility"):
        app._enabled_button_visibility = EnabledButtonVisibility(app)
        for widget in app.allWidgets():
            if is_action_button(widget):
                app._enabled_button_visibility.eventFilter(widget, QtCore.QEvent(QtCore.QEvent.Type.Polish))
    return app._enabled_button_visibility
