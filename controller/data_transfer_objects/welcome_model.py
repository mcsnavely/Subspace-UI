class WelcomeAssetBuilder:
    def __init__(self):
        self.__id = ""
        self.__sequence = ""
        self.__content_type = ""
        self.__content = ""

    def with_id(self, id_):
        if id_ is not None:
            self.__id = id_
        return self

    def with_sequence(self, seq):
        if seq is not None:
            self.__sequence = seq
        return self

    def with_content_type(self, content_type):
        if content_type is not None:
            self.__content_type = content_type
        return self

    def with_content(self, content):
        if content is not None:
            self.__content = content
        return self

    def reset(self):
        self.__init__()

    def build(self):
        asset = WelcomeAsset()
        asset.Id = self.__id
        asset.Sequence = self.__sequence
        asset.Content_type = self.__content_type
        asset.Content = self.__content
        return asset


class WelcomeAsset:
    def __init__(self):
        self.Id = ""
        self.Sequence = ""
        self.Content_type = ""
        self.Content = ""
