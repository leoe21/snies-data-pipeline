import pytest

from src.config import settings


def test_env_int_reads_valid_value(monkeypatch):
    monkeypatch.setenv("SNIES_TEST_INT", "42")
    assert settings._env_int("SNIES_TEST_INT", 7) == 42


def test_env_int_raises_on_invalid_value(monkeypatch):
    monkeypatch.setenv("SNIES_TEST_INT", "not-int")
    with pytest.raises(ValueError, match="debe ser un entero"):
        settings._env_int("SNIES_TEST_INT", 7)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("true", True),
        ("1", True),
        ("yes", True),
        ("false", False),
        ("0", False),
        ("no", False),
    ],
)
def test_env_bool_parses_expected_values(monkeypatch, raw, expected):
    monkeypatch.setenv("SNIES_TEST_BOOL", raw)
    assert settings._env_bool("SNIES_TEST_BOOL", default=False) is expected


def test_env_bool_raises_on_invalid_value(monkeypatch):
    monkeypatch.setenv("SNIES_TEST_BOOL", "maybe")
    with pytest.raises(ValueError, match="debe ser booleana"):
        settings._env_bool("SNIES_TEST_BOOL", default=True)
