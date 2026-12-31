# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from typing import List

import pytest

from tools.filter.message_filter import Filter, SearchFilter
from tools.network_message_container import MessageContainer, MessageWrapper


class TestMessageContainer:

    @pytest.fixture
    def message_container(self, request):
        mc = MessageContainer(request.param)
        yield mc

    @pytest.mark.parametrize("message_container", [200], indirect=True)
    def test_instantiation(self, message_container):
        assert message_container is not None

    @staticmethod
    def add_five_messages(message_container: MessageContainer) -> None:
        message_container.add_message("Hello World!", "localhost", True)
        message_container.add_message("Hello World! 1", "localhost", True)
        message_container.add_message("Hello World! 2", "localhost", True)
        message_container.add_message("Hello World! 3", "localhost", True)
        message_container.add_message("Hello World! 4", "localhost", True)

    @staticmethod
    def validate_five_messages(msgs: List[MessageWrapper]) -> None:
        assert len(msgs) == 5
        assert msgs[0].raw_message == "Hello World!"
        assert msgs[1].raw_message == "Hello World! 1"
        assert msgs[2].raw_message == "Hello World! 2"
        assert msgs[3].raw_message == "Hello World! 3"
        assert msgs[4].raw_message == "Hello World! 4"

    @pytest.mark.parametrize("message_container", [200], indirect=True)
    def test_retrieve_all_messages(self, message_container):
        self.add_five_messages(message_container)

        msgs: List[MessageWrapper] = message_container.get_messages()
        self.validate_five_messages(msgs)

    @pytest.mark.parametrize("message_container", [200], indirect=True)
    def test_check_message_fields(self, message_container):
        message_container.add_message("Hello World!", "localhost", True)

        msgs = message_container.get_messages()
        assert len(msgs) == 1
        assert msgs[0].id > 0
        assert msgs[0].raw_message == "Hello World!"
        assert msgs[0].timestamp is not None
        assert msgs[0].connected_system_name == "localhost"

    @pytest.mark.parametrize("message_container", [2], indirect=True)
    def test_check_message_max(self, message_container):
        self.add_five_messages(message_container)

        msgs = message_container.get_messages()
        assert len(msgs) == 2
        assert msgs[0].raw_message == "Hello World! 3"
        assert msgs[1].raw_message == "Hello World! 4"

    @pytest.mark.parametrize("message_container", [200], indirect=True)
    def test_get_messages_limited(self, message_container):
        self.add_five_messages(message_container)

        msgs = message_container.get_messages(limit=2)
        assert len(msgs) == 2
        assert msgs[0].raw_message == "Hello World! 3"
        assert msgs[1].raw_message == "Hello World! 4"

        msgs = message_container.get_messages(limit=5)
        self.validate_five_messages(msgs)

        msgs = message_container.get_messages(limit=1)
        assert len(msgs) == 1
        assert msgs[0].raw_message == "Hello World! 4"

    @pytest.mark.parametrize("message_container", [200], indirect=True)
    def test_delete_message(self, message_container):
        self.add_five_messages(message_container)

        msgs = message_container.get_messages()
        self.validate_five_messages(msgs)

        message_container.remove_message(msgs[0].id)
        msgs = message_container.get_messages()
        assert len(msgs) == 4
        assert msgs[0].raw_message == "Hello World! 1"
        assert msgs[1].raw_message == "Hello World! 2"
        assert msgs[2].raw_message == "Hello World! 3"
        assert msgs[3].raw_message == "Hello World! 4"

    @pytest.mark.parametrize("message_container", [200], indirect=True)
    def test_delete_message_not_found(self, message_container):
        self.add_five_messages(message_container)

        message_container.remove_message(199)
        msgs = message_container.get_messages()
        assert len(msgs) == 5

    @pytest.mark.parametrize("message_container", [200], indirect=True)
    def test_search_json_message_multiple_matches(self, message_container):
        message_container.add_message('{"requestId": "199", "responseCode": "OK", "payload": "Hello 1"}', "localhost", True)
        message_container.add_message('{"requestId": "200", "responseCode": "INTERNAL_ERROR", "errorMessage": "invalid request"}', "localhost", True)
        message_container.add_message('{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}', "localhost", True)
        message_container.add_message('{"requestId": "202", "responseCode": "BAD_REQUEST"}', "localhost", True)
        message_container.add_message('{"requestId": "203", "responseCode": "OK", "payload": "Hello 3"}', "localhost", True)

        message_filter = Filter().add_field_matcher("responseCode", "OK").add_field_matcher("payload", r"Hello \d")
        msgs = message_container.search(message_filter)

        assert len(msgs) == 3
        assert msgs[0].raw_message == '{"requestId": "199", "responseCode": "OK", "payload": "Hello 1"}'
        assert msgs[1].raw_message == '{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}'
        assert msgs[2].raw_message == '{"requestId": "203", "responseCode": "OK", "payload": "Hello 3"}'

    @pytest.mark.parametrize("message_container", [200], indirect=True)
    def test_search_json_message_limit_matches(self, message_container):
        message_container.add_message('{"requestId": "199", "responseCode": "OK", "payload": "Hello 1"}', "localhost", True)
        message_container.add_message('{"requestId": "200", "responseCode": "INTERNAL_ERROR", "errorMessage": "invalid request"}', "localhost", True)
        message_container.add_message('{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}', "localhost", True)
        message_container.add_message('{"requestId": "202", "responseCode": "BAD_REQUEST"}', "localhost", True)
        message_container.add_message('{"requestId": "203", "responseCode": "OK", "payload": "Hello 3"}', "localhost", True)

        message_filter = Filter().add_field_matcher("responseCode", r"OK").add_field_matcher("payload", r"Hello \d")
        msgs = message_container.search(message_filter, limit=1)

        assert len(msgs) == 1
        assert msgs[0].raw_message == '{"requestId": "203", "responseCode": "OK", "payload": "Hello 3"}'

    @pytest.mark.parametrize("message_container", [200], indirect=True)
    def test_search_json_message_not_found(self, message_container):
        message_container.add_message('{"requestId": "199", "responseCode": "OK", "payload": "Hello 1"}', "localhost", True)
        message_container.add_message('{"requestId": "200", "responseCode": "INTERNAL_ERROR", "errorMessage": "invalid request"}', "localhost", True)
        message_container.add_message('{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}', "localhost", True)
        message_container.add_message('{"requestId": "202", "responseCode": "BAD_REQUEST"}', "localhost", True)
        message_container.add_message('{"requestId": "203", "responseCode": "OK", "payload": "Hello 3"}', "localhost", True)

        message_filter = Filter().add_field_matcher("responseCode", r"OK").add_field_matcher("payload", r"Hello World")
        msgs = message_container.search(message_filter)

        assert len(msgs) == 0

    @pytest.mark.parametrize("message_container", [200], indirect=True)
    def test_search_invalid_json_messages(self, message_container):
        message_container.add_message('testing one', "localhost", True)
        message_container.add_message('testing two', "localhost", True)
        message_container.add_message('}testing three{', "localhost", True)
        message_container.add_message('{testing four', "localhost", True)
        message_container.add_message('testing five', "localhost", True)

        message_filter = Filter().add_field_matcher("responseCode", r"OK").add_field_matcher("payload", r"Hello World")
        msgs = message_container.search(message_filter)

        assert len(msgs) == 0

    @pytest.mark.parametrize("message_container", [200], indirect=True)
    def test_search_skipping_invalid_json_messages(self, message_container):
        message_container.add_message('testing one', "localhost", True)
        message_container.add_message('{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}', "localhost", True)
        message_container.add_message('{"name": "testing four", "responseCode": "abc"}', "localhost", True)
        message_container.add_message('testing five', "localhost", True)
        message_container.add_message('{"requestId": "202", "responseCode": "BAD_REQUEST"}', "localhost", True)

        message_filter = Filter().add_field_matcher("responseCode", r"OK|BAD_REQUEST")
        msgs = message_container.search(message_filter)

        assert len(msgs) == 2
        assert msgs[0].raw_message == '{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}'
        assert msgs[1].raw_message == '{"requestId": "202", "responseCode": "BAD_REQUEST"}'

    @pytest.mark.parametrize("message_container", [200], indirect=True)
    def test_search_with_multiple_matches_on_same_field(self, message_container):
        message_container.add_message('testing one', "localhost", True)
        message_container.add_message('{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}', "localhost", True)
        message_container.add_message('{"name": "testing four", "responseCode": "abc"}', "localhost", True)
        message_container.add_message('testing five', "localhost", True)
        message_container.add_message('{"requestId": "202", "responseCode": "BAD_REQUEST"}', "localhost", True)

        message_filter = Filter().add_field_matcher("payload", r"[a-zA-Z2 ]*").add_field_matcher("payload", "Hello 2")
        msgs = message_container.search(message_filter)

        assert len(msgs) == 1
        assert msgs[0].raw_message == '{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}'

    @pytest.mark.parametrize("message_container", [200], indirect=True)
    def test_search_with_multiple_matches_on_same_field_one_doesnt_match(self, message_container):
        message_container.add_message('testing one', "localhost", True)
        message_container.add_message('{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}', "localhost", True)
        message_container.add_message('{"name": "testing four", "responseCode": "abc"}', "localhost", True)
        message_container.add_message('testing five', "localhost", True)
        message_container.add_message('{"requestId": "202", "responseCode": "BAD_REQUEST"}', "localhost", True)

        message_filter = Filter().add_field_matcher("payload", r"[a-zA-Z2 ]*").add_field_matcher("payload", "boy")
        msgs = message_container.search(message_filter)

        assert len(msgs) == 0

    @pytest.mark.parametrize("message_container", [200], indirect=True)
    def test_full_message_search_finds_field_name_match(self, message_container):
        message_container.add_message('testing one', "localhost", True)
        message_container.add_message('{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}', "localhost", True)
        message_container.add_message('{"name": "testing four", "responseCode": "abc"}', "localhost", True)
        message_container.add_message('testing five', "localhost", True)
        message_container.add_message('{"requestId": "202", "responseCode": "BAD_REQUEST"}', "localhost", True)

        message_filter = SearchFilter().search_pattern(r"responseCode")
        msgs = message_container.search(message_filter)

        assert len(msgs) == 3
        assert msgs[0].raw_message == '{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}'
        assert msgs[1].raw_message == '{"name": "testing four", "responseCode": "abc"}'
        assert msgs[2].raw_message == '{"requestId": "202", "responseCode": "BAD_REQUEST"}'

    @pytest.mark.parametrize("message_container", [200], indirect=True)
    def test_full_message_search_finds_field_value_match(self, message_container):
        message_container.add_message('testing one', "localhost", True)
        message_container.add_message('{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}', "localhost", True)
        message_container.add_message('{"name": "testing four", "responseCode": "abc"}', "localhost", True)
        message_container.add_message('testing five', "localhost", True)
        message_container.add_message('{"requestId": "202", "responseCode": "BAD_REQUEST"}', "localhost", True)

        message_filter = SearchFilter().search_pattern(r"abc")
        msgs = message_container.search(message_filter)

        assert len(msgs) == 1
        assert msgs[0].raw_message == '{"name": "testing four", "responseCode": "abc"}'

    @pytest.mark.parametrize("message_container", [200], indirect=True)
    def test_full_message_search_finds_no_field_name_match(self, message_container):
        message_container.add_message('testing one', "localhost", True)
        message_container.add_message('{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}', "localhost", True)
        message_container.add_message('{"name": "testing four", "responseCode": "abc"}', "localhost", True)
        message_container.add_message('testing five', "localhost", True)
        message_container.add_message('{"requestId": "202", "responseCode": "BAD_REQUEST"}', "localhost", True)

        message_filter = SearchFilter().search_pattern(r"Jonez")
        msgs = message_container.search(message_filter)

        assert len(msgs) == 0

    @pytest.mark.parametrize("message_container", [200], indirect=True)
    def test_full_message_search_finds_no_field_value_match(self, message_container):
        message_container.add_message('testing one', "localhost", True)
        message_container.add_message('{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}', "localhost", True)
        message_container.add_message('{"name": "testing four", "responseCode": "abc"}', "localhost", True)
        message_container.add_message('testing five', "localhost", True)
        message_container.add_message('{"requestId": "202", "responseCode": "BAD_REQUEST"}', "localhost", True)

        message_filter = SearchFilter().search_pattern(r"xyz")
        msgs = message_container.search(message_filter)

        assert len(msgs) == 0

