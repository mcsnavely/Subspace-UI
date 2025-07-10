import base64
import hashlib


class UserBuilder:
    def __init__(self):
        self.__id = ""
        self.__first_name = ""
        self.__last_name = ""
        self.__ip_address = ""
        self.__password = ""
        self.__first_log_in = ""
        self.__last_log_in = ""
        self.__exclude_from_lookup = False
        self.__banned = False
        self.__black_listed = False
        self.__assigned_role_ids = []

    def with_id(self, user_id):
        if user_id is not None:
            self.__id = user_id
        return self

    def with_first_name(self, first_name):
        if first_name is not None:
            self.__first_name = first_name
        return self

    def with_last_name(self, last_name):
        if last_name is not None:
            self.__last_name = last_name
        return self

    def with_password(self, password):
        if password is not None:
            self.__password = password
        return self

    def with_ip_address(self, ip_address):
        if ip_address is not None:
            self.__ip_address = ip_address
        return self

    def with_first_log_in(self, first_log_in):
        if first_log_in is not None:
            self.__first_log_in = first_log_in
        return self

    def with_last_log_in(self, last_log_in):
        if last_log_in is not None:
            self.__last_log_in = last_log_in
        return self

    def exclude_from_lookup(self, exclude_from_lookup):
        if exclude_from_lookup is not None:
            self.__exclude_from_lookup = exclude_from_lookup
        return self

    def banned(self, banned):
        if banned is not None:
            self.__banned = banned
        return self

    def black_listed(self, black_listed):
        if black_listed is not None:
            self.__black_listed = black_listed
        return self

    def with_role_ids(self, role_ids):
        if role_ids is not None:
            self.__assigned_role_ids = role_ids
        return self

    def reset(self):
        self.__init__()

    def _hash(self, clear_password):
        h = hashlib.sha256()
        h.update(clear_password)
        hash_bytes = h.digest()
        encoded_bytes = base64.b64encode(hash_bytes)
        return encoded_bytes.decode("utf-8")

    def build(self):
        user = User()
        user.Id = self.__id
        user.FirstName = self.__first_name
        user.LastName = self.__last_name

        # Do this only if a clear password was entered via ui --vv
        # if len(self.__password) > 0:
        #     user.PasswordHash = self._hash(self.__password.encode("utf-8"))
        user.PasswordHash = self.__password

        user.IpAddress = self.__ip_address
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
        self.PasswordHash = ""
        self.IpAddress = ""
        self.FirstLogIn = ""
        self.LastLogIn = ""
        self.ExcludeFromLookup = False
        self.Banned = False
        self.BlackListed = False
        self.AssignedRoleIds = []
