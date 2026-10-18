import pytest

from config import load_config


@pytest.mark.parametrize("appearance,expected_scheme", [
    ("", "light"),
    ("\n[appearance]\ncolor_scheme = brown\n", "brown"),
    ("\n[appearance]\ncolor_scheme = colorful\n", "colorful"),
])
def test_load_config_reads_connection_and_status_properties(tmp_path, appearance, expected_scheme):
    config_path = tmp_path / "application.properties"
    config_path.write_text(
        "[connection]\n"
        "host = subspace.example\n"
        "port = 701\n"
        "use_encryption = false\n"
        "user_id = 42\n"
        "user_name = Test User\n"
        "password = secret\n"
        "\n"
        "[system_status]\n"
        "refresh_interval_seconds = 30\n" + appearance,
        encoding="utf-8")

    config = load_config(config_path)

    assert config.host == "subspace.example"
    assert config.port == 701
    assert config.use_encryption is False
    assert config.user_id == "42"
    assert config.user_name == "Test User"
    assert config.password == "secret"
    assert config.system_status_refresh_interval_seconds == 30
    assert config.color_scheme == expected_scheme