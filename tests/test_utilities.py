import pytest

from utils.utilities import is_base64_encoded


@pytest.mark.parametrize(("value", "expected"), [
    ("", False), (None, False), ("AAAA", True), ("AA==", True), ("AAA=", True),
    ("AAAAAA==", True), ("A===", False), ("AAAA=", False), ("AA=A", False),
    ("AA\n=", False), ("éAAA", False), ("AAAA" * 250_000, True),
])
def test_base64_detection(value, expected):
    assert is_base64_encoded(value) is expected
