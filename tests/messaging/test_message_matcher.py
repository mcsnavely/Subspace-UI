import base64
import json
import unittest

from controller.services.messaging.MessageMatcher import MessageMatcherBuilder


class DummyMessage:
    req_id = ""
    target_component = ""
    payload = ""

    def __init__(self, req_id="", target_component="", payload=""):
        self.req_id = req_id
        self.target_component = target_component
        self.payload = payload


class TestMessageMatcher(unittest.TestCase):

    def test_instantiate_builder(self):
        builder = MessageMatcherBuilder(False)
        self.assertIsNotNone(builder)

    def test_build_matcher(self):
        matcher = MessageMatcherBuilder(False) \
            .decode_and_unmarshal("payload") \
            .build()
        self.assertIsNotNone(matcher)

    def test_parameterized(self):
        data = [
            {
                "case": "find request id",
                "encode_payload": False,
                "encode_message": False,
                "message": DummyMessage("12345"),
                "matcher": MessageMatcherBuilder(False).having("req_id", "12345").build(),
                "result": True
            },
            {
                "case": "request id not found",
                "encode_payload": False,
                "encode_message": False,
                "message": DummyMessage("12345"),
                "matcher": MessageMatcherBuilder(False).having("req_id", "98765").build(),
                "result": False
            },
            {
                "case": "decode payload and find sub-field",
                "encode_payload": True,
                "encode_message": False,
                "message": DummyMessage("12345", "Test_Component",
                                        "{ \"first_name\": \"jim\", \"last_name\": \"smith\" }"),
                "matcher": MessageMatcherBuilder(False).decode_and_unmarshal("payload")
                .having("payload.last_name", "smith").having("req_id", "12345").build(),
                "result": True
            },
            {
                "case": "decode payload and find sub-field (alternate method)",
                "encode_payload": True,
                "encode_message": False,
                "message": DummyMessage("12345", "Test_Component",
                                        "{ \"first_name\": \"jim\", \"last_name\": \"smith\" }"),
                "matcher": MessageMatcherBuilder(False).decode("payload").unmarshal("payload")
                .having("payload.last_name", "smith").having("req_id", "12345").build(),
                "result": True
            },
            {
                "case": "decode message and payload and find sub-field",
                "encode_payload": True,
                "encode_message": True,
                "message": DummyMessage("12345", "Test_Component",
                                        "{ \"first_name\": \"jim\", \"last_name\": \"smith\" }"),
                "matcher": MessageMatcherBuilder(True).decode("payload").unmarshal("payload")
                .having("payload.last_name", "smith").having("req_id", "12345").build(),
                "result": True
            },
            {
                "case": "decode payload no match due to bad path",
                "encode_payload": True,
                "encode_message": False,
                "message": DummyMessage("12345", "Test_Component",
                                        "{ \"first_name\": \"jim\", \"last_name\": \"smith\" }"),
                "matcher": MessageMatcherBuilder(False).decode_and_unmarshal("payload")
                .having("payload.nothing.bad_name", "smith").having("req_id", "12345").build(),
                "result": False
            },
            {
                "case": "decode payload no match due to data mismatch",
                "encode_payload": True,
                "encode_message": False,
                "message": DummyMessage("12345", "Test_Component",
                                        "{ \"first_name\": \"jim\", \"last_name\": \"smith\" }"),
                "matcher": MessageMatcherBuilder(False).decode_and_unmarshal("payload")
                .having("payload.last_name", "keaton").having("req_id", "12345").build(),
                "result": False
            },
            {
                "case": "decode payload no match due to top-level bad path",
                "encode_payload": True,
                "encode_message": False,
                "message": DummyMessage("12345", "Test_Component",
                                        "{ \"first_name\": \"jim\", \"last_name\": \"smith\" }"),
                "matcher": MessageMatcherBuilder(False).decode_and_unmarshal("payload")
                .having("bats", "12345").build(),
                "result": False
            },
        ]

        for data_item in data:
            with self.subTest(msg=data_item["case"]):
                # base-64 encode payload?
                if data_item["encode_payload"]:
                    data_item["message"].payload = \
                        base64.b64encode(data_item["message"].payload.encode("utf-8")).decode("utf-8")

                # flatten message into json string
                msg = json.dumps(data_item["message"].__dict__)

                # base-64 encode entire message?
                if data_item["encode_message"]:
                    msg = base64.b64encode(msg.encode("utf-8")).decode("utf-8")

                self.assertTrue(data_item["matcher"].matches(msg) == data_item["result"])

    if __name__ == "__main__":
        unittest.main()
