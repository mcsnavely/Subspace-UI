# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import base64
import re

from PyQt6.QtCore import QObject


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
        else:
            expressions.append(expression)
        return self

    def match_all(self, message_dictionary) -> bool:
        for expression_field, expressions in self._match_expressions.items():
            message_field_value = message_dictionary.get(expression_field)
            if message_field_value is None or len(str(message_field_value)) == 0:
                return False
            for expression in expressions:
                if re.fullmatch(expression, str(message_field_value)) is None:
                    return False
        return True


class SearchFilter(QObject):
    base64_pattern = re.compile("^([A-Za-z0-9+/]{4})*([A-Za-z0-9+/]{4}|[A-Za-z0-9+/]{3}=|[A-Za-z0-9+/]{2}==)$")

    def __init__(self):
        super().__init__()
        self._match_expression = None

    @staticmethod
    def is_base64_encoded(s) -> bool:
        if not isinstance(s, str):
            return False
        if not s or len(s) < 1:
            return False
        else:
            return SearchFilter.base64_pattern.fullmatch(s) is not None
    def search_pattern(self, expression):
        self._match_expression = expression
        return self

    def match_all(self, message_dictionary) -> bool:
        for field_name, field_value in message_dictionary.items():
            try:
                if SearchFilter.is_base64_encoded(field_value):
                    field_value = base64.b64decode(field_value).decode("utf-8")
            except Exception as e:
                pass

            try:
                if re.search(self._match_expression, str(field_value)) is not None or \
                        re.search(self._match_expression, str(field_name)) is not None:
                    return True
            except Exception as e:
                pass
        return False

