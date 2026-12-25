import dataclasses
from pathlib import Path

import pytest

from app.core.config import ConfigError, load_settings

SECRET = "s3cr3t-VALUE_0123456789-abcdefghijklm"
VALID = {
    "DCMS_PUBLIC_PORT": "8080",
    "DCMS_DB_HOST": "db",
    "DCMS_DB_NAME": "dcms",
    "DCMS_DB_APP_USER": "dcms_app",
    "DCMS_DB_APP_PASSWORD": SECRET,
}


@pytest.mark.tc("TC-SEC-006")
def test_valid_configuration():
    settings = load_settings(VALID)
    assert settings.allowed_hosts == {"127.0.0.1:8080", "localhost:8080"}
    assert settings.database.port == 3306
    assert SECRET not in repr(settings)
    with pytest.raises(dataclasses.FrozenInstanceError):
        settings.public_port = 1


def test_reference_cache_directory_can_be_configured(tmp_path):
    assert load_settings(VALID).reference_dir == Path("/var/lib/dcms-reference")
    assert load_settings({**VALID, "DCMS_REFERENCE_DIR": str(tmp_path)}).reference_dir == tmp_path


@pytest.mark.tc("TC-SEC-006", "TC-SEC-020", "TC-SUP-M201-012")
@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("DCMS_DB_HOST", ""),
        ("DCMS_DB_HOST", "bad host"),
        ("DCMS_DB_NAME", ""),
        ("DCMS_DB_NAME", "x`; DROP"),
        ("DCMS_DB_APP_USER", ""),
        ("DCMS_DB_APP_USER", "Root User"),
        ("DCMS_DB_APP_PASSWORD", ""),
        ("DCMS_DB_APP_PASSWORD", "CHANGE_ME"),
        ("DCMS_DB_APP_PASSWORD", "ChangeMe-0123456789-0123456789-0123456789"),
        ("DCMS_DB_APP_PASSWORD", "tooshort"),
        ("DCMS_DB_APP_PASSWORD", "has a space 0123456789012345678901234567"),
        ("DCMS_PUBLIC_PORT", "80"),
        ("DCMS_PUBLIC_PORT", "70000"),
        ("DCMS_PUBLIC_PORT", "x"),
        ("DCMS_DB_PORT", "0"),
        ("DCMS_LOG_LEVEL", "DEBUG"),
        ("DCMS_ENV", "production"),
    ],
)
def test_each_invalid_value_is_named_but_never_shown(name, value):
    with pytest.raises(ConfigError) as caught:
        load_settings({**VALID, name: value})
    assert len(caught.value.problems) == 1
    assert caught.value.problems[0].startswith(name)
    assert not value or value not in str(caught.value)


def test_all_problems_are_reported_together():
    with pytest.raises(ConfigError) as caught:
        load_settings({})
    assert len(caught.value.problems) == 4
