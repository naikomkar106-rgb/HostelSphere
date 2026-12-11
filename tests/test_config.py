"""Settings validation and refusal of unsafe production defaults."""

from pathlib import Path
from io import StringIO

import pytest
from alembic import command
from alembic.config import Config
from pydantic import ValidationError

from app.core.config import Settings, get_settings

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("url", [
    "not-a-url", "mysql://demo@localhost/demo", "postgresql://localhost",
    "sqlite://host/file", "postgresql://demo@localhost:bad/demo",
])
def test_invalid_database_urls(url):
    with pytest.raises(ValidationError):
        Settings(database_url=url, _env_file=None)


def test_default_and_postgres_driver(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("APP_ENV", "test")
    assert Settings(_env_file=None).database.get_backend_name() == "sqlite"
    settings = Settings(database_url="postgres://synthetic@localhost/demo", _env_file=None)
    assert settings.database.drivername == "postgresql+psycopg"


@pytest.mark.parametrize("override", [
    {"jwt_secret": None}, {"jwt_secret": "replace-me" * 4},
    {"enable_demo_seed": True}, {"hostel_codes": "bad code"},
    {"database_url": "postgresql://synthetic@localhost/demo"},
])
def test_invalid_production_configuration(override, monkeypatch):
    for name in ("APP_ENV", "JWT_SECRET", "DATABASE_URL", "ENABLE_DEMO_SEED",
                 "HOSTEL_CODES", "DEPARTMENT_CODES"):
        monkeypatch.delenv(name, raising=False)
    options = {
        "app_env": "production",
        "database_url": "postgresql://synthetic@localhost/demo?sslmode=verify-full",
        "jwt_secret": "test-only-value-never-used-for-authentication",
        "hostel_codes": "DEMO-HOSTEL",
        "department_codes": "DEMO-DEPT",
        "enable_demo_seed": False,
    }
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **(options | override))


def test_postgres_revision_compiles_offline(monkeypatch):
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", "postgresql://synthetic@localhost/demo")
    monkeypatch.setenv("HOSTEL_CODES", "DEMO-HOSTEL")
    monkeypatch.setenv("DEPARTMENT_CODES", "DEMO-DEPT")
    get_settings.cache_clear()
    output = StringIO()
    try:
        command.upgrade(Config(str(ROOT / "alembic.ini"), output_buffer=output), "head", sql=True)
    finally:
        get_settings.cache_clear()
    sql = output.getvalue().lower()
    for table in ("users", "rooms", "complaints", "hostel_activities", "fee_ledger", "notices"):
        assert f"create table {table}" in sql
