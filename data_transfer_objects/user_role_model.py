class RoleBuilder:
    def __init__(self):
        self.__id = ""
        self.__name = ""
        self.__enabled = False
        self.__date_created = ""
        self.__super_admin = False
        self.__view_props = False
        self.__edit_props = False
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

    def with_id(self, id_):
        if id_ is not None:
            self.__id = id_
        return self

    def with_name(self, name):
        if name is not None:
            self.__name = name
        return self

    def enabled(self, enabled):
        if enabled is not None:
            self.__enabled = enabled
        return self

    def with_date_created(self, created):
        if created is not None:
            self.__date_created = created
        return self

    def super_admin(self, super_admin):
        if super_admin is not None:
            self.__super_admin = super_admin
        return self

    def view_props(self, view_props):
        if view_props is not None:
            self.__view_props = view_props
        return self

    def edit_props(self, edit_props):
        if edit_props is not None:
            self.__edit_props = edit_props
        return self

    def view_feeds(self, view_feeds):
        if view_feeds is not None:
            self.__view_feeds = view_feeds
        return self

    def subscribe_feeds(self, subscribe_feeds):
        if subscribe_feeds is not None:
            self.__subscribe_feeds = subscribe_feeds
        return self

    def view_messages(self, view_messages):
        if view_messages is not None:
            self.__view_messages = view_messages
        return self

    def post_messages(self, post_messages):
        if post_messages is not None:
            self.__post_messages = post_messages
        return self

    def user_lookup(self, user_lookup):
        if user_lookup is not None:
            self.__user_lookup = user_lookup
        return self

    def all_plugins(self, all_plugins):
        if all_plugins is not None:
            self.__all_plugins = all_plugins
        return self

    def connect_remotely(self, connect_remotely):
        if connect_remotely is not None:
            self.__connect_remotely = connect_remotely
        return self

    def limit_conn_time(self, limit_conn_time):
        if limit_conn_time is not None:
            self.__limit_conn_time = limit_conn_time
        return self

    def minutes_limit(self, minutes_limit):
        if minutes_limit is not None:
            self.__minutes_limit = minutes_limit
        return self

    def limit_daily_conns(self, limit_daily_conns):
        if limit_daily_conns is not None:
            self.__limit_daily_conns = limit_daily_conns
        return self

    def max_daily_conns(self, max_daily_conns):
        if max_daily_conns is not None:
            self.__max_daily_conns = max_daily_conns
        return self

    def accessible_plugins(self, accessible_plugins):
        if accessible_plugins is None:
            self.__accessible_plugins = []
        else:
            self.__accessible_plugins = accessible_plugins
        return self

    def build(self):
        role = Role()
        role.Id = self.__id
        role.Name = self.__name
        role.Enabled = self.__enabled
        role.DateCreated = self.__date_created
        role.SuperAdmin = self.__super_admin
        role.ViewProps = self.__view_props
        role.EditProps = self.__edit_props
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
        self.ViewProps = False
        self.EditProps = False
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
