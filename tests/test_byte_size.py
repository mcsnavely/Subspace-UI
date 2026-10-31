import pytest

from utils.byte_size import format_byte_size


@pytest.mark.parametrize("size, expected", [
    (0, "0 B"),
    (1023, "1023 B"),
    (1024, "1.0 KB"),
    (1536, "1.5 KB"),
    (5 * 1024 ** 2 + 512 * 1024, "5.5 MB"),
    (3 * 1024 ** 3, "3.0 GB"),
    (2 * 1024 ** 4, "2.0 TB"),
    (2048 * 1024 ** 5, "2048.0 PB"),
])
def test_format_byte_size_uses_largest_readable_unit(size, expected):
    assert format_byte_size(size) == expected


@pytest.mark.parametrize("size", [None, -1, "12", True])
def test_format_byte_size_rejects_unknown_sizes(size):
    assert format_byte_size(size) is None
