from PyQt5 import QtWidgets
from PyQt5.QtCore import pyqtSlot

from PyQt5.QtWidgets import QListWidgetItem

from controller.data_transfer_objects.user_role_model import RoleBuilder
from utils.utilities import extract_id_from_label, build_id_name_label, get_now_timestamp
from view.custom_ui_components.custom_ui_controls.list_item_mover_button import ListItemMoverButton


class UserRolesTab(QtWidgets.QWidget):

    def __init__(self, tab_widget, admin_controller):
        super().__init__()
        self.__controller = admin_controller

        self.setObjectName("user_roles_tab")
        tab_widget.addTab(self, "User Roles")

        self.roles = None
        self.plug_ins = None

        role_selection_box = QtWidgets.QComboBox(self)
        self.role_selection_box = role_selection_box
        role_selection_box.setObjectName("role_selection_box")
        role_selection_box.currentIndexChanged.connect(self.role_selection_changed)

        horizontal_layout_widget_2 = QtWidgets.QWidget(self)
        horizontal_layout_widget_2.setObjectName("horizontalLayoutWidget_2")

        horizontal_layout_2 = QtWidgets.QHBoxLayout(horizontal_layout_widget_2)
        horizontal_layout_2.setContentsMargins(0, 0, 0, 0)
        horizontal_layout_2.setObjectName("horizontalLayout_2")

        submit_role_button = QtWidgets.QPushButton(horizontal_layout_widget_2)
        self.submit_role_button = submit_role_button
        submit_role_button.setObjectName("submit_role_button")
        horizontal_layout_2.addWidget(submit_role_button)
        submit_role_button.setText("Submit")
        submit_role_button.clicked.connect(self.update_role)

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

        unaccessible_plugins_list = QtWidgets.QListWidget(role_group_box)
        self.unaccessible_plugins_list = unaccessible_plugins_list
        unaccessible_plugins_list.setObjectName("unaccessible_plugins_list")

        access_plugin_add_button = ListItemMoverButton(role_group_box, self.unaccessible_plugins_list,
                                                       self.accessible_plugins_list)
        self.access_plugin_add_button = access_plugin_add_button
        access_plugin_add_button.setObjectName("access_plugin_add_button")
        access_plugin_add_button.setText("<<")

        access_plugin_remove_button = ListItemMoverButton(role_group_box, self.accessible_plugins_list,
                                                          self.unaccessible_plugins_list)
        self.access_plugin_remove_button = access_plugin_remove_button
        access_plugin_remove_button.setObjectName("access_plugin_remove_button")
        access_plugin_remove_button.setText(">>")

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

        layout = QtWidgets.QVBoxLayout(self)
        layout.addWidget(role_selection_box)
        layout.addWidget(horizontal_layout_widget_2)
        horizontal_layout_2.addStretch()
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
                user_lookup_checkbox, connect_remotely_checkbox)):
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
        plugins = QtWidgets.QGridLayout()
        plugins.addWidget(accessible_plugins_label, 0, 0)
        plugins.addWidget(QtWidgets.QLabel("Available Plug-Ins:", role_group_box), 0, 2)
        plugins.addWidget(accessible_plugins_list, 1, 0)
        plugins.addWidget(unaccessible_plugins_list, 1, 2)
        movers = QtWidgets.QVBoxLayout()
        movers.addWidget(access_plugin_add_button)
        movers.addWidget(access_plugin_remove_button)
        plugins.addLayout(movers, 1, 1)
        for plugin_list in (accessible_plugins_list, unaccessible_plugins_list):
            plugin_list.setMinimumSize(100, 120)
        group_layout.addLayout(plugins)

        self.__controller.roles_model.roles_model_changed.connect(self.roles_change)
        self.__controller.get_roles()

        self.__controller.plugins_model.plugin_model_changed.connect(self.plugins_change)
        self.__controller.get_plugins()

    @pyqtSlot()
    def roles_change(self):
        self.roles = self.__controller.roles_model.contents
        if self.roles is None:
            self.role_selection_box.clear()
            self.clear_roles_ui()
            return

        role_names = []
        for role_id, role in self.roles.items():
            role_names.append(build_id_name_label(role_id, role.name))

        index = self.role_selection_box.currentIndex()
        self.role_selection_box.clear()
        self.role_selection_box.addItems(role_names)
        self.role_selection_box.setCurrentIndex(index)

    @pyqtSlot()
    def plugins_change(self):
        new_plugins = self.__controller.plugins_model.contents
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

        self.limit_connection_time_checkbox.setChecked(False)
        self.minutes_per_connection_text.clear()

        self.limit_daily_connections_checkbox.setChecked(False)
        self.daily_connections_text.clear()
        self.accessible_plugins_list.clear()

        if self.plug_ins is not None:
            self.unaccessible_plugins_list.clear()
            for plugin_id, plugin in self.plug_ins.items():
                new_item = QListWidgetItem()
                new_item.setText(build_id_name_label(plugin.id, plugin.name))
                self.unaccessible_plugins_list.addItem(new_item)

    def role_selection_changed(self):
        if self.roles is None or len(self.roles) == 0:
            self.clear_roles_ui()
            return

        selected_index = self.role_selection_box.currentIndex()
        if selected_index < 0:
            self.clear_roles_ui()
            return
        plugin_id = extract_id_from_label(self.role_selection_box.itemText(selected_index))
        selected_role = self.roles[plugin_id]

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

        self.limit_connection_time_checkbox.setChecked(bool(selected_role.limitConnTime))
        self.minutes_per_connection_text.setPlainText(selected_role.minutesLimit)

        self.limit_daily_connections_checkbox.setChecked(bool(selected_role.limitDailyConns))
        self.daily_connections_text.setPlainText(selected_role.maxDailyConns)

        if self.plug_ins is not None:
            self.accessible_plugins_list.clear()
            for plugin_id in selected_role.accessiblePlugins:
                new_item = QListWidgetItem()
                new_item.setText(build_id_name_label(self.plug_ins[plugin_id].id, self.plug_ins[plugin_id].name))
                self.accessible_plugins_list.addItem(new_item)

            self.unaccessible_plugins_list.clear()
            for plugin_id, plugin in self.plug_ins.items():
                if plugin_id not in selected_role.accessiblePlugins:
                    new_item = QListWidgetItem()
                    new_item.setText(build_id_name_label(plugin.id, plugin.name))
                    self.unaccessible_plugins_list.addItem(new_item)

    def validate_role(self, role, is_new=False):
        errors = []
        if len(role.name) == 0:
            errors.append("Name is required!")
        if is_new and self.roles is not None:
            for role_id, existing_role in self.roles.items():
                if existing_role.name == role.name:
                    errors.append("Role name already exists!")
        return errors

    def add_role(self):
        accessible_plugins = []
        for i in range(self.accessible_plugins_list.count()):
            accessible_plugins.append(extract_id_from_label(self.accessible_plugins_list.item(i).text()))

        new_role = RoleBuilder() \
            .with_date_created(get_now_timestamp()) \
            .with_name(self.role_name_text.toPlainText()) \
            .enabled(self.role_enabled_checkbox.isChecked()) \
            .super_admin(self.super_admin_checkbox.isChecked()) \
            .view_props(self.view_properties_checkbox.isChecked()) \
            .edit_props(self.edit_properties_checkbox.isChecked()) \
            .view_feeds(self.view_feeds_checkbox.isChecked()) \
            .subscribe_feeds(self.subscribe_feeds_checkbox.isChecked()) \
            .view_messages(self.view_messages_checkbox.isChecked()) \
            .post_messages(self.post_messages_checkbox.isChecked()) \
            .user_lookup(self.user_lookup_checkbox.isChecked()) \
            .all_plugins(self.access_all_plugins_checkbox.isChecked()) \
            .connect_remotely(self.connect_remotely_checkbox.isChecked()) \
            .limit_conn_time(self.limit_connection_time_checkbox.isChecked()) \
            .minutes_limit(self.minutes_per_connection_text.toPlainText()) \
            .limit_daily_conns(self.limit_daily_connections_checkbox.isChecked()) \
            .max_daily_conns(self.daily_connections_text.toPlainText()) \
            .accessible_plugins(accessible_plugins) \
            .build()

        errors = self.validate_role(new_role, is_new=True)
        message = "\n".join(errors)
        if len(errors) > 0:
            error_dialog = QtWidgets.QErrorMessage(self)
            error_dialog.showMessage(message)
        else:
            self.__controller.add_role(new_role)
            self.role_selection_box.setCurrentIndex(self.role_selection_box.count() - 1)

    def update_role(self):

        accessible_plugins = []
        for i in range(self.accessible_plugins_list.count()):
            accessible_plugins.append(extract_id_from_label(self.accessible_plugins_list.item(i).text()))

        updated_role = RoleBuilder() \
            .with_id(extract_id_from_label(self.role_selection_box.itemText(self.role_selection_box.currentIndex()))) \
            .with_name(self.role_name_text.toPlainText()) \
            .enabled(self.role_enabled_checkbox.isChecked()) \
            .with_date_created(self.date_created_value_label.text()) \
            .super_admin(self.super_admin_checkbox.isChecked()) \
            .view_props(self.view_properties_checkbox.isChecked()) \
            .edit_props(self.edit_properties_checkbox.isChecked()) \
            .view_feeds(self.view_feeds_checkbox.isChecked()) \
            .subscribe_feeds(self.subscribe_feeds_checkbox.isChecked()) \
            .view_messages(self.view_messages_checkbox.isChecked()) \
            .post_messages(self.post_messages_checkbox.isChecked()) \
            .user_lookup(self.user_lookup_checkbox.isChecked()) \
            .all_plugins(self.access_all_plugins_checkbox.isChecked()) \
            .connect_remotely(self.connect_remotely_checkbox.isChecked()) \
            .limit_conn_time(self.limit_connection_time_checkbox.isChecked()) \
            .minutes_limit(self.minutes_per_connection_text.toPlainText()) \
            .limit_daily_conns(self.limit_daily_connections_checkbox.isChecked()) \
            .max_daily_conns(self.daily_connections_text.toPlainText()) \
            .accessible_plugins(accessible_plugins) \
            .build()

        errors = self.validate_role(updated_role)
        message = "\n".join(errors)
        if len(errors) > 0:
            error_dialog = QtWidgets.QErrorMessage(self)
            error_dialog.showMessage(message)
        else:
            self.__controller.update_role(updated_role)

    def delete_role(self):
        self.__controller.delete_role(self.role_name_text.toPlainText())
