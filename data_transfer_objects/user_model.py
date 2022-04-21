class UserBuilder:
    def __init__(self):
        self.__id = ""
        self.__first_name = ""
        self.__last_name = ""
        self.__ip_address = ""
        self.__key = ""
        self.__first_log_in = ""
        self.__last_log_in = ""

        self.__exclude_from_lookup = False
        self.__banned = False
        self.__black_listed = False

        self.__assigned_role_ids = []

    def with_id(self, user_id):
        self.__id = user_id
        return self

    def with_first_name(self, first_name):
        self.__first_name = first_name
        return self

    def with_last_name(self, last_name):
        self.__last_name = last_name
        return self

    def with_ip_address(self, ip_address):
        self.__ip_address = ip_address
        return self

    def with_key(self, key):
        self.__key = key
        return self

    def with_first_log_in(self, first_log_in):
        self.__first_log_in = first_log_in
        return self

    def with_last_log_in(self, last_log_in):
        self.__last_log_in = last_log_in
        return self

    def exclude_from_lookup(self, exclude_from_lookup):
        self.__exclude_from_lookup = exclude_from_lookup
        return self

    def banned(self, banned):
        self.__banned = banned
        return self

    def black_listed(self, black_listed):
        self.__black_listed = black_listed
        return self

    def with_role_ids(self, role_ids):
        self.__assigned_role_ids = role_ids
        return self

    def reset(self):
        self.__init__()

    def build(self):
        user = User()
        user.Id = self.__id
        user.FirstName = self.__first_name
        user.LastName = self.__last_name
        user.IpAddress = self.__ip_address
        user.Key = self.__key
        user.FirstLogIn = self.__first_log_in
        user.LastLogIn = self.__last_log_in
        user.ExcludeFromLookup = self.__exclude_from_lookup
        user.Banned = self.__banned
        user.BlackListed = self.__black_listed
        user.AssignedRoleIds = self.__assigned_role_ids
        return user


class User:
    def __init__(self):
        self.Id = ""
        self.FirstName = ""
        self.LastName = ""
        self.IpAddress = ""
        self.Key = ""
        self.FirstLogIn = ""
        self.LastLogIn = ""

        self.ExcludeFromLookup = False
        self.Banned = False
        self.BlackListed = False

        self.AssignedRoleIds = []
