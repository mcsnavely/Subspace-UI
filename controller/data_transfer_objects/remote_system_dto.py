class SystemBuilder:
    def __init__(self):
        self.__addressbook_id = None
        self.__system_name = ""
        self.__ip_address = ""
        self.__remote_login_id = ""
        self.__user_id = ""
        self.__user_name = ""
        self.__password = ""

    def with_id(self, id_):
        if id_ is not None:
            self.__addressbook_id = id_
        return self

    def with_name(self, name):
        if name is not None:
            self.__system_name = name
        return self

    def with_ip_address(self, ip_address):
        if ip_address is not None:
            self.__ip_address = ip_address
        return self

    def with_remote_login_id(self, remote_login_id):
        if remote_login_id is not None:
            self.__remote_login_id = remote_login_id
        return self

    def with_user_id(self, user_id):
        if user_id is not None:
            self.__user_id = user_id
        return self

    def with_user_name(self, user_name):
        if user_name is not None:
            self.__user_name = user_name
        return self

    def with_password(self, password):
        if password is not None:
            self.__password = password
        return self

    def build(self):
        system = RemoteSystemDto()
        system.AddressBookId = self.__addressbook_id
        system.SystemName = self.__system_name
        system.IpAddress = self.__ip_address
        system.RemoteLoginId = self.__remote_login_id
        system.UserId = self.__user_id
        system.UserName = self.__user_name
        system.Password = self.__password
        return system


class RemoteSystemDto:

    def __init__(self):
        self.AddressBookId = None
        self.SystemName = ""
        self.IpAddress = ""
        self.RemoteLoginId = ""
        self.UserId = ""
        self.UserName = ""
        self.Password = ""
