import pytest
from pydantic import ValidationError

from app.core.config import Settings

GOOD = dict(app_env="production", database_url="postgresql+psycopg://a:b@db/x", jwt_secret="k9" * 24,
            celery_eager=False, ssrf_allow_hosts="", cors_origins="https://ci.example.com",
            credentials_key="q7" * 24)


def test_good_production_settings():
    assert Settings(**GOOD).cors_origins == ["https://ci.example.com"]


@pytest.mark.parametrize("bad", [
    {"jwt_secret": "dev-only-secret-change-me-0123456789abcdef"}, {"jwt_secret": "short"},
    {"database_url": "sqlite:///x.db"}, {"celery_eager": True}, {"ssrf_allow_hosts": "demo-sites"}, {"cors_origins": "*"},
    {"credentials_key": ""}, {"credentials_key": "change-me" * 5},
])
def test_unsafe_production_settings_are_refused(bad):
    with pytest.raises(ValidationError) as e:
        Settings(**{**GOOD, **bad})
    assert "0123456789abcdef" not in str(e.value)          # the message must not print the secret
