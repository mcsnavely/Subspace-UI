class PluginBuilder:
    def __init__(self):
        self.__id = ""
        self.__name = ""
        self.__version = ""
        self.__key = ""
        self.__description = ""

    def with_id(self, plugin_id):
        if plugin_id is not None:
            self.__id = plugin_id
        return self

    def with_name(self, name):
        if name is not None:
            self.__name = name
        return self

    def with_version(self, version):
        if version is not None:
            self.__version = version
        return self

    def with_key(self, key):
        if key is not None:
            self.__key = key
        return self

    def with_description(self, description):
        if description is not None:
            self.__description = description
        return self

    def build(self):
        p = PlugIn()
        p.Id = self.__id
        p.Name = self.__name
        p.Version = self.__version
        p.Key = self.__key
        p.Description = self.__description
        return p


class PlugIn:
    def __init__(self):
        self.Id = ""
        self.Name = ""
        self.Version = ""
        self.Key = ""
        self.Description = ""
