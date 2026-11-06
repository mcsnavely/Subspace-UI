from PyQt5 import QtWidgets
from PyQt5.QtCore import Qt, pyqtSlot

from PyQt5.QtWidgets import QListWidgetItem

from utils.utilities import extract_id_from_label, build_id_name_label
from view.custom_ui_components.admin.role_edit_dialog import RoleEditDialog
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout


class UserRolesTab(QtWidgets.QWidget):

    def __init__(self, tab_widget, admin_controller):
        super().__init__()
        self.__controller = admin_controller

        self.setObjectName("user_roles_tab")
        tab_widget.addTab(self, "User Roles")

        self.roles = None
        self.plug_ins = None
        self.selected_role_id = None

        role_selection_box = QtWidgets.QComboBox(self)
        self.role_selection_box = role_selection_box
        role_selection_box.setObjectName("role_selection_box")
        role_selection_box.currentIndexChanged.connect(self.role_selection_changed)

        horizontal_layout_widget_2 = QtWidgets.QWidget(self)
        horizontal_layout_widget_2.setObjectName("horizontalLayoutWidget_2")

        horizontal_layout_2 = ButtonFlowLayout(horizontal_layout_widget_2)
        horizontal_layout_2.setContentsMargins(0, 0, 0, 0)
        horizontal_layout_2.setObjectName("horizontalLayout_2")

        submit_role_button = QtWidgets.QPushButton(horizontal_layout_widget_2)
        self.submit_role_button = submit_role_button
        submit_role_button.setObjectName("submit_role_button")
        horizontal_layout_2.addWidget(submit_role_button)
        submit_role_button.setText("Edit Role")
        submit_role_button.clicked.connect(self.edit_role)

        new_role_button = QtWidgets.QPushButton(horizontal_layout_widget_2)
        self.new_role_button = new_role_button
        new_role_button.setObjectName("new_role_button")
        horizontal_layout_2.addWidget(new_role_button)
        new_role_button.setText("New Role")
        new_role_button.clicked.connect(self.add_role)

        delete_role_button = QtWidgets.QPushButton(horizontal_layout_widget_2)
        self.delete_role_button = delete_role_button
        delete_role_button.setObjectName("delete_role_button")
        horizontal_layout_2.addWidget(delete_role_button)
        delete_role_button.setText("Delete Role")
        delete_role_button.clicked.connect(self.delete_role)

        role_group_box = QtWidgets.QGroupBox(self)
        role_group_box.setObjectName("role_group_box")
        role_group_box.setTitle("Role")

        role_name_label = QtWidgets.QLabel(role_group_box)
        role_name_label.setObjectName("role_name_label")
        role_name_label.setText("Name: ")

        role_enabled_label = QtWidgets.QLabel(role_group_box)
        role_enabled_label.setObjectName("role_enabled_label")
        role_enabled_label.setText("Enabled: ")

        role_access_modifiers_label = QtWidgets.QLabel(role_group_box)
        role_access_modifiers_label.setObjectName("role_access_modifiers_label")
        role_access_modifiers_label.setText("Access Modifiers: ")

        date_created_label = QtWidgets.QLabel(role_group_box)
        date_created_label.setObjectName("date_created_label")
        date_created_label.setText("Date Created:")

        role_enabled_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.role_enabled_checkbox = role_enabled_checkbox
        role_enabled_checkbox.setText("")
        role_enabled_checkbox.setObjectName("role_enabled_checkbox")

        role_name_text = QtWidgets.QPlainTextEdit(role_group_box)
        self.role_name_text = role_name_text
        role_name_text.setObjectName("role_name_text")

        date_created_value_label = QtWidgets.QLabel(role_group_box)
        self.date_created_value_label = date_created_value_label
        date_created_value_label.setObjectName("date_created_value_label")
        date_created_value_label.setText("Never")

        access_all_plugins_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.access_all_plugins_checkbox = access_all_plugins_checkbox
        access_all_plugins_checkbox.setObjectName("access_all_plugins_checkbox")
        access_all_plugins_checkbox.setText("Access All Plug-Ins")

        subscribe_feeds_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.subscribe_feeds_checkbox = subscribe_feeds_checkbox
        subscribe_feeds_checkbox.setObjectName("subscribe_feeds_checkbox")
        subscribe_feeds_checkbox.setText("Feeds Subscribe")

        limit_daily_connections_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.limit_daily_connections_checkbox = limit_daily_connections_checkbox
        limit_daily_connections_checkbox.setObjectName("limit_daily_connections_checkbox")
        limit_daily_connections_checkbox.setText("Limit Daily Connections")

        limit_connection_time_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.limit_connection_time_checkbox = limit_connection_time_checkbox
        limit_connection_time_checkbox.setObjectName("limit_connection_time_checkbox")
        limit_connection_time_checkbox.setText("Limit Connection Time")

        connect_remotely_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.connect_remotely_checkbox = connect_remotely_checkbox
        connect_remotely_checkbox.setObjectName("connect_remotely_checkbox")
        connect_remotely_checkbox.setText("Connect Remotely")

        edit_properties_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.edit_properties_checkbox = edit_properties_checkbox
        edit_properties_checkbox.setObjectName("edit_properties_checkbox")
        edit_properties_checkbox.setText("Edit Properties")

        user_lookup_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.user_lookup_checkbox = user_lookup_checkbox
        user_lookup_checkbox.setObjectName("user_lookup_checkbox")
        user_lookup_checkbox.setText("User Lookup")

        post_messages_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.post_messages_checkbox = post_messages_checkbox
        post_messages_checkbox.setObjectName("post_messages_checkbox")
        post_messages_checkbox.setText("Post Messages")

        super_admin_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.super_admin_checkbox = super_admin_checkbox
        super_admin_checkbox.setObjectName("super_admin_checkbox")
        super_admin_checkbox.setText("Is Super Admin")

        max_daily_connections_label = QtWidgets.QLabel(role_group_box)
        max_daily_connections_label.setObjectName("max_daily_connections_label")
        max_daily_connections_label.setText("Max Daily Connections: ")

        time_per_connection_label = QtWidgets.QLabel(role_group_box)
        time_per_connection_label.setObjectName("time_per_connection_label")
        time_per_connection_label.setText("Time Limit Per Connection: ")

        minutes_per_connection_text = QtWidgets.QPlainTextEdit(role_group_box)
        self.minutes_per_connection_text = minutes_per_connection_text
        minutes_per_connection_text.setObjectName("minutes_per_connection_text")

        daily_connections_text = QtWidgets.QPlainTextEdit(role_group_box)
        self.daily_connections_text = daily_connections_text
        daily_connections_text.setObjectName("daily_connections_text")

        accessible_plugins_list = QtWidgets.QListWidget(role_group_box)
        self.accessible_plugins_list = accessible_plugins_list
        accessible_plugins_list.setObjectName("accessible_plugins_list")
        accessible_plugins_list.setSelectionMode(QtWidgets.QAbstractItemView.NoSelection)
        accessible_plugins_list.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        accessible_plugins_list.setDragDropMode(QtWidgets.QAbstractItemView.NoDragDrop)

        minutes_label = QtWidgets.QLabel(role_group_box)
        minutes_label.setObjectName("minutes_label")
        minutes_label.setText("minutes")

        accessible_plugins_label = QtWidgets.QLabel(role_group_box)
        accessible_plugins_label.setObjectName("accessible_plugins_label")
        accessible_plugins_label.setText("Accessible Plug-Ins: ")

        view_properties_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.view_properties_checkbox = view_properties_checkbox
        view_properties_checkbox.setObjectName("view_properties_checkbox")
        view_properties_checkbox.setText("View Properties")

        view_messages_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.view_messages_checkbox = view_messages_checkbox
        view_messages_checkbox.setObjectName("view_messages_checkbox")
        view_messages_checkbox.setText("View Messages")

        view_feeds_checkbox = QtWidgets.QCheckBox(role_group_box)
        self.view_feeds_checkbox = view_feeds_checkbox
        view_feeds_checkbox.setObjectName("view_feeds_checkbox")
        view_feeds_checkbox.setText("View Feeds")

        for attribute, text in (
                ("upload_files_checkbox", "Upload Files"),
                ("download_files_checkbox", "Download Files"),
                ("view_files_checkbox", "View Files")):
            checkbox = QtWidgets.QCheckBox(text, role_group_box)
            checkbox.setObjectName(attribute)
            setattr(self, attribute, checkbox)

        layout = QtWidgets.QVBoxLayout(self)
        layout.addWidget(role_selection_box)
        layout.addWidget(horizontal_layout_widget_2)
        scroll = QtWidgets.QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        scroll.setWidget(role_group_box)
        layout.addWidget(scroll, 1)
        group_layout = QtWidgets.QVBoxLayout(role_group_box)
        form = QtWidgets.QFormLayout()
        form.setFieldGrowthPolicy(QtWidgets.QFormLayout.AllNonFixedFieldsGrow)
        form.addRow(role_name_label, role_name_text)
        form.addRow(role_enabled_label, role_enabled_checkbox)
        role_enabled_checkbox.setSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        form.addRow(date_created_label, date_created_value_label)
        role_name_text.setFixedHeight(36)
        group_layout.addLayout(form)
        group_layout.addWidget(role_access_modifiers_label)
        permissions = QtWidgets.QGridLayout()
        for index, checkbox in enumerate((
                super_admin_checkbox, access_all_plugins_checkbox,
                view_properties_checkbox, edit_properties_checkbox,
                view_feeds_checkbox, subscribe_feeds_checkbox,
                view_messages_checkbox, post_messages_checkbox,
                user_lookup_checkbox, connect_remotely_checkbox,
                self.upload_files_checkbox, self.download_files_checkbox, self.view_files_checkbox)):
            checkbox.setSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
            permissions.addWidget(checkbox, index // 2, index % 2)
        group_layout.addLayout(permissions)
        limits = QtWidgets.QFormLayout()
        for checkbox in (limit_connection_time_checkbox, limit_daily_connections_checkbox):
            checkbox.setSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        limits.addRow(limit_connection_time_checkbox)
        time_limit = QtWidgets.QHBoxLayout()
        time_limit.addWidget(minutes_per_connection_text)
        time_limit.addWidget(minutes_label)
        limits.addRow(time_per_connection_label, time_limit)
        limits.addRow(limit_daily_connections_checkbox)
        limits.addRow(max_daily_connections_label, daily_connections_text)
        for field in (minutes_per_connection_text, daily_connections_text):
            field.setFixedHeight(36)
        group_layout.addLayout(limits)
        group_layout.addWidget(accessible_plugins_label)
        group_layout.addWidget(accessible_plugins_list, 1)
        accessible_plugins_list.setMinimumSize(100, 120)

        role_name_text.setReadOnly(True)
        minutes_per_connection_text.setReadOnly(True)
        daily_connections_text.setReadOnly(True)
        for checkbox in (role_enabled_checkbox, super_admin_checkbox, access_all_plugins_checkbox,
                         view_properties_checkbox, edit_properties_checkbox, view_feeds_checkbox,
                         subscribe_feeds_checkbox, view_messages_checkbox, post_messages_checkbox,
                         user_lookup_checkbox, connect_remotely_checkbox,
                         self.upload_files_checkbox, self.download_files_checkbox, self.view_files_checkbox,
                         limit_connection_time_checkbox, limit_daily_connections_checkbox):
            checkbox.setEnabled(False)

        self.__controller.roles_model.roles_model_changed.connect(self.roles_change)
        self.__controller.get_roles()

        self.__controller.plugins_model.plugin_model_changed.connect(self.plugins_change)
        self.__controller.get_plugins()

    @pyqtSlot()
    def roles_change(self):
        self.roles = self.__controller.roles_model.contents or {}
        role_ids = list(self.roles)
        self.role_selection_box.blockSignals(True)
        self.role_selection_box.clear()
        self.role_selection_box.addItems(
            [build_id_name_label(role_id, self.roles[role_id].name) for role_id in role_ids])
        if self.selected_role_id in self.roles:
            selected_index = role_ids.index(self.selected_role_id)
        else:
            selected_index = 0 if role_ids else -1
        self.role_selection_box.setCurrentIndex(selected_index)
        self.role_selection_box.blockSignals(False)
        self.role_selection_changed()

    @pyqtSlot()
    def plugins_change(self):
        new_plugins = self.__controller.plugins_model.contents or {}
        # remove the deleted plugin(s) from all roles
        if self.plug_ins is not None and len(self.plug_ins) > 0 and len(self.plug_ins) > len(new_plugins):
            for key in set(self.plug_ins) - set(new_plugins):
                print("removing key " + key + " from all roles")
                if self.roles is not None:
                    for role_id, role in self.roles.items():
                        if key in role.accessiblePlugins:
                            role.accessiblePlugins.remove(key)
                            self.__controller.update_role(role)

        self.plug_ins = new_plugins
        self.role_selection_changed()

    def clear_roles_ui(self):
        self.submit_role_button.setEnabled(False)
        self.delete_role_button.setEnabled(False)
        self.role_name_text.clear()
        self.role_enabled_checkbox.setChecked(False)
        self.date_created_value_label.clear()

        self.super_admin_checkbox.setChecked(False)
        self.view_properties_checkbox.setChecked(False)
        self.edit_properties_checkbox.setChecked(False)
        self.view_feeds_checkbox.setChecked(False)
        self.subscribe_feeds_checkbox.setChecked(False)
        self.view_messages_checkbox.setChecked(False)
        self.post_messages_checkbox.setChecked(False)
        self.user_lookup_checkbox.setChecked(False)
        self.access_all_plugins_checkbox.setChecked(False)
        self.connect_remotely_checkbox.setChecked(False)
        self.upload_files_checkbox.setChecked(False)
        self.download_files_checkbox.setChecked(False)
        self.view_files_checkbox.setChecked(False)

        self.limit_connection_time_checkbox.setChecked(False)
        self.minutes_per_connection_text.clear()

        self.limit_daily_connections_checkbox.setChecked(False)
        self.daily_connections_text.clear()
        self.accessible_plugins_list.clear()

    def selected_role(self):
        selected_index = self.role_selection_box.currentIndex()
        if not self.roles or selected_index < 0:
            return None
        return self.roles.get(extract_id_from_label(self.role_selection_box.itemText(selected_index)))

    def role_selection_changed(self):
        selected_role = self.selected_role()
        if selected_role is None:
            self.clear_roles_ui()
            return

        self.selected_role_id = selected_role.id
        self.submit_role_button.setEnabled(True)
        self.delete_role_button.setEnabled(True)

        self.role_name_text.setPlainText(selected_role.name)
        self.role_enabled_checkbox.setChecked(bool(selected_role.enabled))
        self.date_created_value_label.setText(selected_role.dateCreated)

        self.super_admin_checkbox.setChecked(bool(selected_role.superAdmin))
        self.view_properties_checkbox.setChecked(bool(selected_role.viewProps))
        self.edit_properties_checkbox.setChecked(bool(selected_role.editProps))
        self.view_feeds_checkbox.setChecked(bool(selected_role.viewFeeds))
        self.subscribe_feeds_checkbox.setChecked(bool(selected_role.subscribeFeeds))
        self.view_messages_checkbox.setChecked(bool(selected_role.viewMessages))
        self.post_messages_checkbox.setChecked(bool(selected_role.postMessages))
        self.user_lookup_checkbox.setChecked(bool(selected_role.userLookup))
        self.access_all_plugins_checkbox.setChecked(bool(selected_role.allPlugins))
        self.connect_remotely_checkbox.setChecked(bool(selected_role.connectRemotely))
        self.upload_files_checkbox.setChecked(bool(selected_role.uploadFiles))
        self.download_files_checkbox.setChecked(bool(selected_role.downloadFiles))
        self.view_files_checkbox.setChecked(bool(selected_role.viewFiles))

        self.limit_connection_time_checkbox.setChecked(bool(selected_role.limitConnTime))
        self.minutes_per_connection_text.setPlainText(selected_role.minutesLimit)

        self.limit_daily_connections_checkbox.setChecked(bool(selected_role.limitDailyConns))
        self.daily_connections_text.setPlainText(selected_role.maxDailyConns)

        self.accessible_plugins_list.clear()
        for plugin_id in selected_role.accessiblePlugins:
            plugin = (self.plug_ins or {}).get(plugin_id)
            text = build_id_name_label(plugin.id, plugin.name) if plugin is not None else str(plugin_id)
            item = QListWidgetItem(text)
            item.setFlags(Qt.ItemIsEnabled)
            self.accessible_plugins_list.addItem(item)

    def add_role(self):
        existing_names = {role.name for role in (self.roles or {}).values()}
        dialog = RoleEditDialog(self.plug_ins, existing_names=existing_names, parent=self)
        if dialog.exec_() == QtWidgets.QDialog.Accepted:
            self.__controller.add_role(dialog.to_role())

    def edit_role(self):
        selected_role = self.selected_role()
        if selected_role is None:
            return
        existing_names = {
            role.name for role_id, role in self.roles.items() if role_id != selected_role.id
        }
        dialog = RoleEditDialog(self.plug_ins, role=selected_role, existing_names=existing_names, parent=self)
        if dialog.exec_() == QtWidgets.QDialog.Accepted:
            self.__controller.update_role(dialog.to_role())

    def delete_role(self):
        selected_role = self.selected_role()
        if selected_role is not None:
            self.__controller.delete_role(selected_role.name)
