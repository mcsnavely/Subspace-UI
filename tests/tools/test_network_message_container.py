from tools.filter.message_filter import Filter, SearchFilter
from tools.network_message_container import MessageContainer


class TestMessageContainer:

    def test_instantiation(self):
        container = MessageContainer()
        assert container is not None

    def test_retrieve_all_messages(self):
        container = MessageContainer()
        container.add_message("Hello World!", "localhost", True)
        container.add_message("Hello World! 1", "localhost", True)
        container.add_message("Hello World! 2", "localhost", True)
        container.add_message("Hello World! 3", "localhost", True)
        container.add_message("Hello World! 4", "localhost", True)

        msgs = container.get_messages()
        assert len(msgs) == 5
        assert msgs[0].raw_message == "Hello World!"
        assert msgs[1].raw_message == "Hello World! 1"
        assert msgs[2].raw_message == "Hello World! 2"
        assert msgs[3].raw_message == "Hello World! 3"
        assert msgs[4].raw_message == "Hello World! 4"

    def test_check_message_fields(self):
        container = MessageContainer()
        container.add_message("Hello World!", "localhost", True)

        msgs = container.get_messages()
        assert len(msgs) == 1
        assert msgs[0].id > 0
        assert msgs[0].raw_message == "Hello World!"
        assert msgs[0].timestamp is not None
        assert msgs[0].connected_system_name == "localhost"

    def test_check_message_max(self):
        container = MessageContainer(max_messages=2)
        container.add_message("Hello World!", "localhost", True)
        container.add_message("Hello World! 1", "localhost", True)
        container.add_message("Hello World! 2", "localhost", True)
        container.add_message("Hello World! 3", "localhost", True)
        container.add_message("Hello World! 4", "localhost", True)

        msgs = container.get_messages()
        assert len(msgs) == 2
        assert msgs[0].raw_message == "Hello World! 3"
        assert msgs[1].raw_message == "Hello World! 4"

    def test_get_messages_limited(self):
        container = MessageContainer()
        container.add_message("Hello World!", "localhost", True)
        container.add_message("Hello World! 1", "localhost", True)
        container.add_message("Hello World! 2", "localhost", True)
        container.add_message("Hello World! 3", "localhost", True)
        container.add_message("Hello World! 4", "localhost", True)

        msgs = container.get_messages(limit=2)
        assert len(msgs) == 2
        assert msgs[0].raw_message == "Hello World! 3"
        assert msgs[1].raw_message == "Hello World! 4"

        msgs = container.get_messages(limit=5)
        assert len(msgs) == 5
        assert msgs[0].raw_message == "Hello World!"
        assert msgs[1].raw_message == "Hello World! 1"
        assert msgs[2].raw_message == "Hello World! 2"
        assert msgs[3].raw_message == "Hello World! 3"
        assert msgs[4].raw_message == "Hello World! 4"

        msgs = container.get_messages(limit=1)
        assert len(msgs) == 1
        assert msgs[0].raw_message == "Hello World! 4"

    def test_delete_message(self):
        container = MessageContainer()
        container.add_message("Hello World!", "localhost", True)
        container.add_message("Hello World! 1", "localhost", True)
        container.add_message("Hello World! 2", "localhost", True)
        container.add_message("Hello World! 3", "localhost", True)
        container.add_message("Hello World! 4", "localhost", True)

        msgs = container.get_messages()
        assert len(msgs) == 5
        assert msgs[0].raw_message == "Hello World!"
        assert msgs[1].raw_message == "Hello World! 1"
        assert msgs[2].raw_message == "Hello World! 2"
        assert msgs[3].raw_message == "Hello World! 3"
        assert msgs[4].raw_message == "Hello World! 4"

        container.remove_message(msgs[0].id)
        msgs = container.get_messages()
        assert len(msgs) == 4
        assert msgs[0].raw_message == "Hello World! 1"
        assert msgs[1].raw_message == "Hello World! 2"
        assert msgs[2].raw_message == "Hello World! 3"
        assert msgs[3].raw_message == "Hello World! 4"

    def test_delete_message_not_found(self):
        container = MessageContainer()
        container.add_message("Hello World!", "localhost", True)
        container.add_message("Hello World! 1", "localhost", True)
        container.add_message("Hello World! 2", "localhost", True)
        container.add_message("Hello World! 3", "localhost", True)
        container.add_message("Hello World! 4", "localhost", True)

        container.remove_message(199)
        msgs = container.get_messages()
        assert len(msgs) == 5

    def test_search_json_message_multiple_matches(self):
        container = MessageContainer()
        container.add_message('{"requestId": "199", "responseCode": "OK", "payload": "Hello 1"}', "localhost", True)
        container.add_message('{"requestId": "200", "responseCode": "INTERNAL_ERROR", "errorMessage": "invalid request"}', "localhost", True)
        container.add_message('{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}', "localhost", True)
        container.add_message('{"requestId": "202", "responseCode": "BAD_REQUEST"}', "localhost", True)
        container.add_message('{"requestId": "203", "responseCode": "OK", "payload": "Hello 3"}', "localhost", True)

        message_filter = Filter().add_field_matcher("responseCode", "OK").add_field_matcher("payload", r"Hello \d")
        msgs = container.search(message_filter)

        assert len(msgs) == 3
        assert msgs[0].raw_message == '{"requestId": "199", "responseCode": "OK", "payload": "Hello 1"}'
        assert msgs[1].raw_message == '{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}'
        assert msgs[2].raw_message == '{"requestId": "203", "responseCode": "OK", "payload": "Hello 3"}'

    def test_search_json_message_limit_matches(self):
        container = MessageContainer()
        container.add_message('{"requestId": "199", "responseCode": "OK", "payload": "Hello 1"}', "localhost", True)
        container.add_message('{"requestId": "200", "responseCode": "INTERNAL_ERROR", "errorMessage": "invalid request"}', "localhost", True)
        container.add_message('{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}', "localhost", True)
        container.add_message('{"requestId": "202", "responseCode": "BAD_REQUEST"}', "localhost", True)
        container.add_message('{"requestId": "203", "responseCode": "OK", "payload": "Hello 3"}', "localhost", True)

        message_filter = Filter().add_field_matcher("responseCode", r"OK").add_field_matcher("payload", r"Hello \d")
        msgs = container.search(message_filter, limit=1)

        assert len(msgs) == 1
        assert msgs[0].raw_message == '{"requestId": "203", "responseCode": "OK", "payload": "Hello 3"}'

    def test_search_json_message_not_found(self):
        container = MessageContainer()
        container.add_message('{"requestId": "199", "responseCode": "OK", "payload": "Hello 1"}', "localhost", True)
        container.add_message('{"requestId": "200", "responseCode": "INTERNAL_ERROR", "errorMessage": "invalid request"}', "localhost", True)
        container.add_message('{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}', "localhost", True)
        container.add_message('{"requestId": "202", "responseCode": "BAD_REQUEST"}', "localhost", True)
        container.add_message('{"requestId": "203", "responseCode": "OK", "payload": "Hello 3"}', "localhost", True)

        message_filter = Filter().add_field_matcher("responseCode", r"OK").add_field_matcher("payload", r"Hello World")
        msgs = container.search(message_filter)

        assert len(msgs) == 0

    def test_search_invalid_json_messages(self):
        container = MessageContainer()
        container.add_message('testing one', "localhost", True)
        container.add_message('testing two', "localhost", True)
        container.add_message('}testing three{', "localhost", True)
        container.add_message('{testing four', "localhost", True)
        container.add_message('testing five', "localhost", True)

        message_filter = Filter().add_field_matcher("responseCode", r"OK").add_field_matcher("payload", r"Hello World")
        msgs = container.search(message_filter)

        assert len(msgs) == 0

    def test_search_skipping_invalid_json_messages(self):
        container = MessageContainer()
        container.add_message('testing one', "localhost", True)
        container.add_message('{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}', "localhost", True)
        container.add_message('{"name": "testing four", "responseCode": "abc"}', "localhost", True)
        container.add_message('testing five', "localhost", True)
        container.add_message('{"requestId": "202", "responseCode": "BAD_REQUEST"}', "localhost", True)

        message_filter = Filter().add_field_matcher("responseCode", r"OK")
        msgs = container.search(message_filter)

        assert len(msgs) == 2
        assert msgs[0].raw_message == '{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}'
        assert msgs[1].raw_message == '{"requestId": "202", "responseCode": "BAD_REQUEST"}'

    def test_search_with_multiple_matches_on_same_field(self):
        container = MessageContainer()
        container.add_message('testing one', "localhost", True)
        container.add_message('{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}', "localhost", True)
        container.add_message('{"name": "testing four", "responseCode": "abc"}', "localhost", True)
        container.add_message('testing five', "localhost", True)
        container.add_message('{"requestId": "202", "responseCode": "BAD_REQUEST"}', "localhost", True)

        message_filter = Filter().add_field_matcher("payload", r"[a-zA-Z2 ]*").add_field_matcher("payload", "Hello 2")
        msgs = container.search(message_filter)

        assert len(msgs) == 1
        assert msgs[0].raw_message == '{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}'

    def test_search_with_multiple_matches_on_same_field_one_doesnt_match(self):
        container = MessageContainer()
        container.add_message('testing one', "localhost", True)
        container.add_message('{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}', "localhost", True)
        container.add_message('{"name": "testing four", "responseCode": "abc"}', "localhost", True)
        container.add_message('testing five', "localhost", True)
        container.add_message('{"requestId": "202", "responseCode": "BAD_REQUEST"}', "localhost", True)

        message_filter = Filter().add_field_matcher("payload", r"[a-zA-Z2 ]*").add_field_matcher("payload", "boy")
        msgs = container.search(message_filter)

        assert len(msgs) == 0

    def test_full_message_search_finds_field_name_match(self):
        container = MessageContainer()
        container.add_message('testing one', "localhost", True)
        container.add_message('{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}', "localhost", True)
        container.add_message('{"name": "testing four", "responseCode": "abc"}', "localhost", True)
        container.add_message('testing five', "localhost", True)
        container.add_message('{"requestId": "202", "responseCode": "BAD_REQUEST"}', "localhost", True)

        message_filter = SearchFilter().search_pattern(r"responseCode")
        msgs = container.search(message_filter)

        assert len(msgs) == 3
        assert msgs[0].raw_message == '{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}'
        assert msgs[1].raw_message == '{"name": "testing four", "responseCode": "abc"}'
        assert msgs[2].raw_message == '{"requestId": "202", "responseCode": "BAD_REQUEST"}'

    def test_full_message_search_finds_field_value_match(self):
        container = MessageContainer()
        container.add_message('testing one', "localhost", True)
        container.add_message('{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}', "localhost", True)
        container.add_message('{"name": "testing four", "responseCode": "abc"}', "localhost", True)
        container.add_message('testing five', "localhost", True)
        container.add_message('{"requestId": "202", "responseCode": "BAD_REQUEST"}', "localhost", True)

        message_filter = SearchFilter().search_pattern(r"abc")
        msgs = container.search(message_filter)

        assert len(msgs) == 1
        assert msgs[0].raw_message == '{"name": "testing four", "responseCode": "abc"}'

    def test_full_message_search_finds_no_field_name_match(self):
        container = MessageContainer()
        container.add_message('testing one', "localhost", True)
        container.add_message('{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}', "localhost", True)
        container.add_message('{"name": "testing four", "responseCode": "abc"}', "localhost", True)
        container.add_message('testing five', "localhost", True)
        container.add_message('{"requestId": "202", "responseCode": "BAD_REQUEST"}', "localhost", True)

        message_filter = SearchFilter().search_pattern(r"Jonez")
        msgs = container.search(message_filter)

        assert len(msgs) == 0

    def test_full_message_search_finds_no_field_value_match(self):
        container = MessageContainer()
        container.add_message('testing one', "localhost", True)
        container.add_message('{"requestId": "201", "responseCode": "OK", "payload": "Hello 2"}', "localhost", True)
        container.add_message('{"name": "testing four", "responseCode": "abc"}', "localhost", True)
        container.add_message('testing five', "localhost", True)
        container.add_message('{"requestId": "202", "responseCode": "BAD_REQUEST"}', "localhost", True)

        message_filter = SearchFilter().search_pattern(r"xyz")
        msgs = container.search(message_filter)

        assert len(msgs) == 0
