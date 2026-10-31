import base64
import json

import pytest

from controller.services.session.remote_session import RemoteSession
from utils.utilities import decode_error_text


@pytest.mark.parametrize("payload, expected", [
    (base64.b64encode(b"User is banned").decode("ascii"), "User is banned"),
    ("Plain text error", "Plain text error"),
    ("", ""),
    (None, None),
    # Valid base64 that decodes to binary is not readable text, so the raw value is kept.
    (base64.b64encode(b"\x00\xff\x10").decode("ascii"), base64.b64encode(b"\x00\xff\x10").decode("ascii")),
])
def test_decode_error_text(payload, expected):
    assert decode_error_text(payload) == expected


@pytest.mark.parametrize("response, reason", [
    ({"responseCode": "BAD_REQUEST", "payload": base64.b64encode(b"User is banned").decode("ascii")},
     "User is banned"),
    ({"responseCode": "BAD_REQUEST", "payload": "User is banned"}, "User is banned"),
    ({"responseCode": "NOT_AUTHORIZED", "errorMessage": "Bad password", "payload": "ignored"}, "Bad password"),
])
def test_rejected_logon_reports_server_reason(qtbot, response, reason):
    session = RemoteSession("127.0.0.1", 1, "7", "Live.7", "secret", False, None)
    failures = []
    session.remote_system_connection_failed.connect(failures.append)

    session.received_logon_response(json.dumps(response))

    assert failures == ["Unable to connect to 127.0.0.1:1 -- response code is {0}\n{1}".format(
        response["responseCode"], reason)]
    assert not session.network_status_model.connected
