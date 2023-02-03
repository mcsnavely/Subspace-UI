import re

from PyQt5.QtCore import QObject


class Filter(QObject):
    def __init__(self):
        super().__init__()
        self._match_expressions = {}

    def add_field_matcher(self, field_name, expression):
        if field_name is None or expression is None:
            return
        expressions = self._match_expressions.get(field_name)
        if expressions is None or len(expressions) == 0:
            expressions = [expression]
            self._match_expressions[field_name] = expressions
        return self

    def match_all(self, message_dictionary) -> bool:
        for field_name, field_value in message_dictionary.items():
            expressions = self._match_expressions.get(field_name)
            if expressions is None or len(expressions) == 0:
                continue
            for expression in expressions:
                if re.fullmatch(expression, str(field_value)) is None:
                    return False
        return True





