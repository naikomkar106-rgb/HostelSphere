"""Test fixtures. Database creation occurs only when the suite is run."""

from pathlib import Path

import bcrypt
import pytest
from alembic import command
from alembic.config import Config

from app.core.config import Settings, get_settings
from app.core.database import build_engine, build_session_factory

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def demo_hash():
    return bcrypt.hashpw(b"synthetic-test-only", bcrypt.gensalt(rounds=4)).decode("ascii")


@pytest.fixture
def sqlite_foundation(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'foundation.db').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("ENABLE_DEMO_SEED", "false")
    monkeypatch.setenv("HOSTEL_CODES", "DEMO-HOSTEL")
    monkeypatch.setenv("DEPARTMENT_CODES", "DEMO-DEPT")
    get_settings.cache_clear()
    settings = Settings(_env_file=None)
    command.upgrade(Config(str(ROOT / "alembic.ini")), "head")
    engine = build_engine(settings)
    try:
        yield settings, engine, build_session_factory(engine, settings)
    finally:
        engine.dispose()
        get_settings.cache_clear()
