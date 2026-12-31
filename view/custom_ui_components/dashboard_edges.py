# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from PyQt6 import QtCore, QtWidgets


class DashboardEdges(QtCore.QObject):
    def __init__(self, layout, dashboard, rows, panels):
        super().__init__(dashboard)
        self.__dashboard = dashboard
        self.__rows = rows
        self.__panels = panels
        self.__collapsed = set()
        self.__sizes = {}
        self.__tabs = {}
        self.__settings = None
        for side, indices in (("left", (0, 2)), ("right", (1, 3))):
            rail = QtWidgets.QTabBar()
            rail.setObjectName("dashboard_{}_edge".format(side))
            rail.setShape(QtWidgets.QTabBar.Shape.RoundedWest if side == "left" else QtWidgets.QTabBar.Shape.RoundedEast)
            rail.setExpanding(False)
            rail.setDrawBase(False)
            rail.setAccessibleName("{} dashboard panel controls".format(side.capitalize()))
            for index in indices:
                tab = rail.addTab(panels[index].title())
                self.__tabs[index] = (rail, tab)
            rail.tabBarClicked.connect(
                lambda tab, indices=indices: self.toggle(indices[tab]) if tab >= 0 else None)
            if side == "left":
                layout.insertWidget(0, rail)
            else:
                layout.addWidget(rail)
        self.__update_controls()

    def remember_state(self, settings=None):
        settings = settings if settings is not None else QtCore.QSettings("SubSpace", "SubSpace-UI")
        key = "DashboardPanels/{}/collapsed".format(self.__dashboard.window().objectName())
        saved = settings.value(key, [])
        names = {panel.objectName() for panel in self.__panels}
        if not isinstance(saved, list) or any(not isinstance(name, str) or name not in names for name in saved):
            print("Unable to restore dashboard collapse state; using the default layout.")
            saved = []
        collapsed = set(saved)
        if len(collapsed) == len(self.__panels):
            print("All dashboard panels were saved as collapsed; keeping Main open.")
            collapsed.discard(self.__panels[0].objectName())
        self.__settings = None
        # Expand first so changing an existing layout never trips the last-open-panel guard.
        for index in tuple(self.__collapsed):
            self.toggle(index)
        for index, panel in enumerate(self.__panels):
            if panel.objectName() in collapsed:
                self.toggle(index)
        self.__settings = settings
        self.__settings_key = key
        self.__save_state()

    def __save_state(self):
        if self.__settings is not None:
            self.__settings.setValue(
                self.__settings_key,
                [panel.objectName() for index, panel in enumerate(self.__panels) if index in self.__collapsed])
            self.__settings.sync()
            if self.__settings.status() != QtCore.QSettings.Status.NoError:
                print("Unable to save dashboard collapse state.")

    def toggle(self, index):
        panel = self.__panels[index]
        row = self.__rows[index // 2]
        restoring = index in self.__collapsed
        if not restoring and len(self.__collapsed) == len(self.__panels) - 1:
            return
        for splitter in (row, self.__dashboard):
            if all(not splitter.widget(i).isHidden() for i in range(splitter.count())):
                self.__sizes[splitter] = splitter.sizes()
        if restoring:
            self.__collapsed.remove(index)
        else:
            self.__collapsed.add(index)
        panel.setVisible(restoring)
        row.setVisible(any(not self.__panels[i].isHidden()
                           for i in range(index // 2 * 2, index // 2 * 2 + 2)))
        if restoring:
            for splitter in (row, self.__dashboard):
                sizes = self.__sizes.get(splitter)
                if sizes:
                    splitter.setSizes(sizes)
        self.__update_controls()
        self.__save_state()

    def __update_controls(self):
        for index, (rail, tab) in self.__tabs.items():
            collapsed = index in self.__collapsed
            title = self.__panels[index].title()
            rail.setTabText(tab, "{} {}".format("+" if collapsed else "-", title))
            rail.setTabToolTip(tab, "{} {}".format("Expand" if collapsed else "Collapse", title))
            rail.setTabEnabled(tab, collapsed or len(self.__collapsed) < len(self.__panels) - 1)
