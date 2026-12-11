"""Additive name migration on a disposable database."""

from datetime import datetime
from pathlib import Path

import sqlalchemy as sa
from alembic import command
from alembic.config import Config

from app.core.config import Settings, get_settings
from app.core.database import build_engine


def test_additive_name_migration_preserves_all_legacy_columns(tmp_path, monkeypatch, demo_hash):
    url = f"sqlite:///{(tmp_path / 'name-upgrade.db').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("ENABLE_DEMO_SEED", "false")
    monkeypatch.setenv("HOSTEL_CODES", "DEMO-HOSTEL")
    monkeypatch.setenv("DEPARTMENT_CODES", "DEMO-DEPT")
    get_settings.cache_clear()
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    engine = build_engine(Settings(_env_file=None))
    try:
        command.upgrade(config, "0002_user_is_active")
        meta = sa.MetaData()
        users = sa.Table("users", meta, autoload_with=engine)
        rooms = sa.Table("rooms", meta, autoload_with=engine)
        stamp = datetime(2026, 1, 1)
        with engine.begin() as db:
            db.execute(rooms.insert().values(id=41, hostel_code="DEMO-HOSTEL", room_number="G1",
                                            room_type="attached", capacity=2, created_at=stamp))
            identities = [
                {"id": 11, "role": "warden", "staff_id": "DEMO-WARDEN-001", "hostel_code": "DEMO-HOSTEL"},
                {"id": 12, "role": "student", "usn": "DEMO-STUDENT-001", "hostel_code": "DEMO-HOSTEL",
                 "department_code": "DEMO-DEPT", "room_id": 41, "confirmed_room_type": "attached",
                 "room_type_confirmed_by": 11, "room_type_confirmed_at": stamp},
                {"id": 13, "role": "principal", "staff_id": "DEMO-PRINCIPAL-001"},
                {"id": 14, "role": "hod", "staff_id": "DEMO-HOD-001", "department_code": "DEMO-DEPT"},
                {"id": 15, "role": "student", "usn": "SYNTHETIC-NONDEMO", "hostel_code": "DEMO-HOSTEL",
                 "department_code": "DEMO-DEPT", "is_active": False},
            ]
            for item in identities:
                db.execute(users.insert().values(password_hash=demo_hash, created_at=stamp, **item))
            snapshot = db.execute(sa.select(users).order_by(users.c.id)).all()
        command.upgrade(config, "0003_user_full_name")
        updated = sa.Table("users", sa.MetaData(), autoload_with=engine)
        with engine.connect() as db:
            assert db.execute(sa.select(users).order_by(users.c.id)).all() == snapshot
            assert db.scalars(sa.select(updated.c.full_name).order_by(updated.c.id)).all() == [
                "Demo Warden", "Demo Student", "Demo Principal", "Demo HOD", None,
            ]
            assert db.exec_driver_sql("PRAGMA foreign_key_check").all() == []
    finally:
        engine.dispose()
        get_settings.cache_clear()
