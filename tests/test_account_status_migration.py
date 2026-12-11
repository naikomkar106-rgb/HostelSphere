"""Verification for the additive users.is_active migration."""

from datetime import datetime
from io import StringIO
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from sqlalchemy.exc import IntegrityError

from app.core.config import Settings, get_settings
from app.core.database import build_engine
from app.models import UserAccount

ROOT = Path(__file__).resolve().parents[1]
CREATED_AT = datetime(2026, 1, 1)


def configure_database(monkeypatch, url: str) -> None:
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("ENABLE_DEMO_SEED", "false")
    monkeypatch.setenv("HOSTEL_CODES", "DEMO-HOSTEL")
    monkeypatch.setenv("DEPARTMENT_CODES", "DEMO-DEPT")
    get_settings.cache_clear()


def test_account_status_upgrade_preserves_existing_rows(tmp_path, monkeypatch, demo_hash):
    url = f"sqlite:///{(tmp_path / 'status-upgrade.db').as_posix()}"
    configure_database(monkeypatch, url)
    config = Config(str(ROOT / "alembic.ini"))
    engine = build_engine(Settings(_env_file=None))
    try:
        command.upgrade(config, "0001_foundation")
        metadata = sa.MetaData()
        rooms = sa.Table("rooms", metadata, autoload_with=engine)
        users = sa.Table("users", metadata, autoload_with=engine)
        assert "is_active" not in users.c

        def insert_user(connection, **fields):
            connection.execute(users.insert().values(
                password_hash=demo_hash, created_at=CREATED_AT, **fields,
            ))

        with engine.begin() as connection:
            connection.execute(rooms.insert().values(
                id=7, created_at=CREATED_AT, hostel_code="DEMO-HOSTEL", room_number="7",
                room_type="attached", capacity=1,
            ))
            insert_user(connection, id=11, role="warden", staff_id="LEGACY-WARDEN",
                        hostel_code="DEMO-HOSTEL")
            insert_user(connection, id=12, role="student", usn="LEGACY-STUDENT",
                        hostel_code="DEMO-HOSTEL", department_code="DEMO-DEPT", room_id=7,
                        preferred_room_type="attached", confirmed_room_type="attached",
                        room_type_confirmed_by=11, room_type_confirmed_at=CREATED_AT)
            insert_user(connection, id=13, role="principal", staff_id="LEGACY-PRINCIPAL")
            insert_user(connection, id=14, role="hod", staff_id="LEGACY-HOD",
                        department_code="DEMO-DEPT")
            prior_users = connection.execute(sa.select(users).order_by(users.c.id)).all()
            prior_room = connection.execute(sa.select(rooms)).one()

        command.upgrade(config, "0002_user_is_active")
        new_users = sa.Table("users", sa.MetaData(), autoload_with=engine)
        assert new_users.c.is_active.nullable is False
        with engine.begin() as connection:
            assert connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one() == (
                "0002_user_is_active"
            )
            assert connection.execute(sa.select(users).order_by(users.c.id)).all() == prior_users
            assert connection.execute(sa.select(rooms)).one() == prior_room
            assert connection.scalars(sa.select(new_users.c.is_active).order_by(new_users.c.id)).all() == [True] * 4
            assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []
            # The legacy Table omits is_active: the database default must supply it.
            insert_user(connection, id=15, role="principal", staff_id="AFTER-UPGRADE")
            assert connection.scalar(
                sa.select(new_users.c.is_active).where(new_users.c.id == 15)
            ) is True
    finally:
        engine.dispose()
        get_settings.cache_clear()


def test_new_account_status_defaults_and_rejects_null(sqlite_foundation, demo_hash):
    _, engine, factory = sqlite_foundation
    with factory.begin() as session:
        account = UserAccount(role="principal", staff_id="ORM-DEFAULT", password_hash=demo_hash)
        session.add(account)
        session.flush()
        assert account.is_active is True
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(UserAccount.__table__.insert().values(
            role="principal", staff_id="INVALID-NULL", password_hash=demo_hash, is_active=None,
        ))


def test_postgresql_account_status_revision_compiles_offline(monkeypatch):
    configure_database(monkeypatch, "postgresql://synthetic@localhost/demo")
    output = StringIO()
    try:
        command.upgrade(
            Config(str(ROOT / "alembic.ini"), output_buffer=output),
            "0001_foundation:0002_user_is_active",
            sql=True,
        )
    finally:
        get_settings.cache_clear()
    sql = " ".join(output.getvalue().lower().split())
    assert "alter table users add column is_active boolean default true not null" in sql
    assert "create table" not in sql
