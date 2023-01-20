# todo -- FINISH AND TEST ME

FROM = 0
TO = 1


class BaseMapper:
    def __init__(self):
        self._mappings = []

class GenericFieldToFieldMapper(BaseMapper):

    def __init__(self):
        super().__init__()

    def add_mapping(self, from_field_name, to_field_name):
        self._mappings.append((from_field_name, to_field_name))

    def map(self, from_object, to_object):
        for mapping in self._mappings:
            if hasattr(from_object, mapping[FROM]) and hasattr(to_object, mapping[TO]):
                setattr(to_object, mapping[TO], getattr(from_object, mapping[FROM]))
