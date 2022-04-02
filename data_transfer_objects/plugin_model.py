class Plugin:
    def __init__(self, name=None, description=None, version=None, fingerprint_hash=None, enabled=False):
        self.__name = name
        self.__description = description
        self.__version = version
        self.__fingerprint_hash = fingerprint_hash
        self.__enabled = enabled

    def get_name(self):
        return self.__name

    def set_name(self, name):
        self.__name = name

    def get_description(self):
        return self.__description

    def set_description(self, description):
        self.__description = description

    def get_version(self):
        return self.__version

    def set_version(self, version):
        self.__version = version

    def get_fingerprint_hash(self):
        return self.__fingerprint_hash

    def set_fingerprint_hash(self, fingerprint_hash):
        self.__fingerprint_hash = fingerprint_hash

    def is_enabled(self):
        return self.__enabled

    def set_enabled(self, enabled):
        self.__enabled = enabled
