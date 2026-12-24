import pytest
from pydantic import ValidationError

from app.core.config import Settings

SAFE_PRODUCTION = {
    "ENVIRONMENT": "production",
    "SECRET_KEY": "k" * 40,
    "FIRST_SUPERUSER_PASSWORD": "a-private-owner-password",
    "FIRST_SUPERVISOR_PASSWORD": "a-private-supervisor-password",
    "CORS_ORIGINS": ["https://factory.example.com"],
}


def make(**values):
    return Settings(_env_file=None, **values)


@pytest.mark.parametrize("scheme", ["postgresql", "postgres"])
def test_plain_postgres_url_uses_the_installed_driver(scheme):
    settings = make(DATABASE_URL=f"{scheme}://u:p@db:5432/x")
    assert settings.sync_database_url == "postgresql+psycopg2://u:p@db:5432/x"


@pytest.mark.parametrize("url", ["sqlite:///./dev.db", "postgresql+psycopg2://u:p@db/x"])
def test_other_database_urls_are_left_alone(url):
    assert make(DATABASE_URL=url).sync_database_url == url


def test_safe_production_settings_are_accepted():
    assert make(**SAFE_PRODUCTION).ENVIRONMENT == "production"


@pytest.mark.parametrize(
    "unsafe",
    [
        {"SECRET_KEY": "supersecret_manufacturing_dev_jwt_key_9876543210"},
        {"SECRET_KEY": "CHANGE_THIS_TO_A_SECURE_RANDOM_SECRET_KEY_IN_PRODUCTION"},
        {"SECRET_KEY": "short"},
        {"FIRST_SUPERUSER_PASSWORD": "AdminOwnerPassword123!"},
        {"FIRST_SUPERVISOR_PASSWORD": "SupervisorPassword123!"},
        {"CORS_ORIGINS": ["*"]},
    ],
)
def test_unsafe_production_settings_are_refused(unsafe):
    with pytest.raises(ValidationError, match=next(iter(unsafe))):
        make(**{**SAFE_PRODUCTION, **unsafe})


def test_production_check_ignores_letter_case():
    with pytest.raises(ValidationError):
        make(**{**SAFE_PRODUCTION, "ENVIRONMENT": "Production", "SECRET_KEY": "short"})
