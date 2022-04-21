import base64
import json

from PyQt5.QtCore import QObject, pyqtSignal

from data_transfer_objects.user_role_model import RoleBuilder


class RolesProvider(QObject):
    roles_changed = pyqtSignal(dict)

    def __init__(self, service):
        super().__init__()
        self.roles = None
        self.service = service

        # self.roles = {
        #     "1": {"Id": "1", "Name": "Guest"},
        #     "2": {"Id": "2", "Name": "Registered User"},
        #     "3": {"Id": "3", "Name": "Admin"},
        # }

    # def update_roles(self):
    #     self.roles_changed.emit(self.roles)

    def get_roles(self):
        payload = self.service.read_properties_by_group("roles")
        roles = {}
        print(payload)
        if payload["Properties"] is not None:
            for i in range(len(payload["Properties"])):
                decoded_value = base64.b64decode(payload["Properties"][i]["Value"])
                role_data = json.loads(decoded_value)

                role = RoleBuilder() \
                    .with_id(str(payload["Properties"][i]["Id"])) \
                    .with_name(payload["Properties"][i]["Name"]) \
                    .enabled(role_data["Enabled"]) \
                    .with_date_created(role_data["DateCreated"]) \
                    .super_admin(role_data["SuperAdmin"]) \
                    .view_system_props(role_data["ViewSystemProps"]) \
                    .edit_system_props(role_data["EditSystemProps"]) \
                    .view_plugins(role_data["ViewPlugins"]) \
                    .edit_plugins(role_data["EditPlugins"]) \
                    .view_props(role_data["ViewProps"]) \
                    .edit_props(role_data["EditProps"]) \
                    .view_users(role_data["ViewUsers"]) \
                    .edit_users(role_data["EditUsers"]) \
                    .view_roles(role_data["ViewRoles"]) \
                    .edit_roles(role_data["EditRoles"]) \
                    .view_feeds(role_data["ViewFeeds"]) \
                    .subscribe_feeds(role_data["SubscribeFeeds"]) \
                    .view_messages(role_data["ViewMessages"]) \
                    .post_messages(role_data["PostMessages"]) \
                    .user_lookup(role_data["UserLookup"]) \
                    .all_plugins(role_data["AllPlugins"]) \
                    .connect_remotely(role_data["ConnectRemotely"]) \
                    .limit_conn_time(role_data["LimitConnTime"]) \
                    .minutes_limit(role_data["MinutesLimit"]) \
                    .limit_daily_conns(role_data["LimitDailyConns"]) \
                    .max_daily_conns(role_data["MaxDailyConns"]) \
                    .accessible_plugins(role_data["AccessiblePlugins"]) \
                    .build()

                roles[role.Id] = role

            if self.roles != roles:
                self.roles = roles
                self.roles_changed.emit(self.roles)




