# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtCore, QtWidgets


class UiStyle(QtWidgets.QProxyStyle):
    """Shared spacing and label associations without overriding explicit layouts."""

    def __init__(self):
        super().__init__("Fusion")

    def pixelMetric(self, metric, option=None, widget=None):
        if metric in (QtWidgets.QStyle.PixelMetric.PM_LayoutHorizontalSpacing,
                      QtWidgets.QStyle.PixelMetric.PM_LayoutVerticalSpacing):
            return 8
        if metric in (QtWidgets.QStyle.PixelMetric.PM_LayoutLeftMargin, QtWidgets.QStyle.PixelMetric.PM_LayoutTopMargin,
                      QtWidgets.QStyle.PixelMetric.PM_LayoutRightMargin, QtWidgets.QStyle.PixelMetric.PM_LayoutBottomMargin):
            return 12
        return super().pixelMetric(metric, option, widget)

    def polish(self, target):
        result = super().polish(target)
        if not isinstance(target, QtWidgets.QWidget):
            return result
        for form in target.findChildren(QtWidgets.QFormLayout):
            for row in range(form.rowCount()):
                label_item = form.itemAt(row, QtWidgets.QFormLayout.ItemRole.LabelRole)
                field_item = form.itemAt(row, QtWidgets.QFormLayout.ItemRole.FieldRole)
                if label_item is None or field_item is None:
                    continue
                label, field = label_item.widget(), field_item.widget()
                if not isinstance(label, QtWidgets.QLabel) or field is None:
                    continue
                if label.buddy() is None and field.focusPolicy() != QtCore.Qt.FocusPolicy.NoFocus:
                    label.setBuddy(field)
                if not field.accessibleName():
                    field.setAccessibleName(label.text().replace("&", "").rstrip(": "))
        return result
