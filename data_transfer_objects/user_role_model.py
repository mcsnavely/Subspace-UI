class RoleBuilder:
    def __init__(self):
        self.__id = ""
        self.__name = ""
        self.__enabled = ""
        self.__date_created = ""
        self.__super_admin = False
        self.__view_system_props = False
        self.__edit_system_props = False
        self.__view_plugins = False
        self.__edit_plugins = False
        self.__view_props = False
        self.__edit_props = False
        self.__view_users = False
        self.__edit_users = False
        self.__view_roles = False
        self.__edit_roles = False
        self.__view_feeds = False
        self.__subscribe_feeds = False
        self.__view_messages = False
        self.__post_messages = False
        self.__user_lookup = False
        self.__all_plugins = False
        self.__connect_remotely = False
        self.__limit_conn_time = False
        self.__minutes_limit = ""
        self.__limit_daily_conns = False
        self.__max_daily_conns = ""
        self.__accessible_plugins = []

    def with_id(self, id):
        self.__id = id
        return self

    def with_name(self, name):
        self.__name = name
        return self

    def enabled(self, enabled):
        self.__enabled = enabled
        return self

    def with_date_created(self, created):
        self.__date_created = created
        return self

    def super_admin(self, super_admin):
        self.__super_admin = super_admin
        return self

    def view_system_props(self, view):
        self.__view_system_props = view
        return self

    def edit_system_props(self, edit):
        self.__edit_system_props = edit
        return self

    def view_plugins(self, view):
        self.__view_plugins = view
        return self

    def edit_plugins(self, edit):
        self.__edit_plugins = edit
        return self

    def view_props(self, view_props):
        self.__view_props = view_props
        return self

    def edit_props(self, edit_props):
        self.__edit_props = edit_props
        return self

    def view_users(self, view_users):
        self.__view_users = view_users
        return self

    def edit_users(self, edit_users):
        self.__edit_users = edit_users
        return self

    def view_roles(self, view_roles):
        self.__view_roles = view_roles
        return self

    def edit_roles(self, edit_roles):
        self.__edit_roles = edit_roles
        return self

    def view_feeds(self, view_feeds):
        self.__view_feeds = view_feeds
        return self

    def subscribe_feeds(self, subscribe_feeds):
        self.__subscribe_feeds = subscribe_feeds
        return self

    def view_messages(self, view_messages):
        self.__view_messages = view_messages
        return self

    def post_messages(self, post_messages):
        self.__post_messages = post_messages
        return self

    def user_lookup(self, user_lookup):
        self.__user_lookup = user_lookup
        return self

    def all_plugins(self, all_plugins):
        self.__all_plugins = all_plugins
        return self

    def connect_remotely(self, connect_remotely):
        self.__connect_remotely = connect_remotely
        return self

    def limit_conn_time(self, limit_conn_time):
        self.__limit_conn_time = limit_conn_time
        return self

    def minutes_limit(self, minutes_limit):
        self.__minutes_limit = minutes_limit
        return self

    def limit_daily_conns(self, limit_daily_conns):
        self.__limit_daily_conns = limit_daily_conns
        return self

    def max_daily_conns(self, max_daily_conns):
        self.__max_daily_conns = max_daily_conns
        return self

    def accessible_plugins(self, accessible_plugins):
        self.__accessible_plugins = accessible_plugins
        return self

    def build(self):
        role = Role()
        role.Id = self.__id
        role.Name = self.__name
        role.Enabled = self.__enabled
        role.DateCreated = self.__date_created
        role.SuperAdmin = self.__super_admin
        role.ViewSystemProps = self.__view_system_props
        role.EditSystemProps = self.__edit_system_props
        role.ViewPlugins = self.__view_plugins
        role.EditPlugins = self.__edit_plugins
        role.ViewProps = self.__view_props
        role.EditProps = self.__edit_props
        role.ViewUsers = self.__view_users
        role.EditUsers = self.__edit_users
        role.ViewRoles = self.__view_roles
        role.EditRoles = self.__edit_roles
        role.ViewFeeds = self.__view_feeds
        role.SubscribeFeeds = self.__subscribe_feeds
        role.ViewMessages = self.__view_messages
        role.PostMessages = self.__post_messages
        role.UserLookup = self.__user_lookup
        role.AllPlugins = self.__all_plugins
        role.ConnectRemotely = self.__connect_remotely
        role.LimitConnTime = self.__limit_conn_time
        role.MinutesLimit = self.__minutes_limit
        role.LimitDailyConns = self.__limit_daily_conns
        role.MaxDailyConns = self.__max_daily_conns
        role.AccessiblePlugins = self.__accessible_plugins
        return role


class Role:
    def __init__(self):
        self.Id = ""
        self.Name = ""
        self.Enabled = ""
        self.DateCreated = ""
        self.SuperAdmin = False
        self.ViewSystemProps = False
        self.EditSystemProps = False
        self.ViewPlugins = False
        self.EditPlugins = False
        self.ViewProps = False
        self.EditProps = False
        self.ViewUsers = False
        self.EditUsers = False
        self.ViewRoles = False
        self.EditRoles = False
        self.ViewFeeds = False
        self.SubscribeFeeds = False
        self.ViewMessages = False
        self.PostMessages = False
        self.UserLookup = False
        self.AllPlugins = False
        self.ConnectRemotely = False
        self.LimitConnTime = False
        self.MinutesLimit = ""
        self.LimitDailyConns = False
        self.MaxDailyConns = ""
        self.AccessiblePlugins = []
