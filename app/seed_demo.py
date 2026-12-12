"""Opt-in synthetic accounts. Run only against migrated local SQLite."""

from getpass import GetPassWarning, getpass
from pathlib import Path
from warnings import catch_warnings, simplefilter

import bcrypt
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings, get_settings
from app.core.database import build_engine, build_session_factory
from app.models import UserAccount

DEMO_HOSTEL = "DEMO-HOSTEL"
DEMO_DEPARTMENT = "DEMO-DEPT"
DEMO_ACCOUNTS = (
    {"role": "student", "usn": "DEMO-STUDENT-001",
     "full_name": "Demo Student",
     "hostel_code": DEMO_HOSTEL, "department_code": DEMO_DEPARTMENT},
    {"role": "warden", "staff_id": "DEMO-WARDEN-001", "hostel_code": DEMO_HOSTEL, "full_name": "Demo Warden"},
    {"role": "principal", "staff_id": "DEMO-PRINCIPAL-001", "full_name": "Demo Principal"},
    {"role": "hod", "staff_id": "DEMO-HOD-001", "department_code": DEMO_DEPARTMENT, "full_name": "Demo HOD"},
)


def require_demo_settings(settings: Settings) -> None:
    if settings.app_env not in {"development", "test"} or not settings.enable_demo_seed:
        raise ValueError("Demo seeding requires explicit opt-in outside production.")
    if settings.database.get_backend_name() != "sqlite" or settings.database.database == ":memory:":
        raise ValueError("Demo seeding requires a migrated local SQLite file.")
    if settings.database.query:
        raise ValueError("Demo seeding requires a plain SQLite file URL.")
    database_path = Path(settings.database.database).resolve()
    if database_path.drive.startswith(("\\\\", "//")) or str(database_path).startswith("//"):
        raise ValueError("Demo seeding does not support network paths.")
    if not ({"ANUJ-BOYS"} <= settings.hostels and "CSE" in settings.departments
            or DEMO_HOSTEL in settings.hostels and DEMO_DEPARTMENT in settings.departments):
        raise ValueError("Demo seeding requires the configured local sample scopes.")


def seed_demo(settings: Settings, password: str) -> int:
    require_demo_settings(settings)
    password_bytes = password.encode("utf-8")
    if len(password) < 12 or len(password_bytes) > 72:
        raise ValueError("Choose a demo password of at least 12 characters and at most 72 UTF-8 bytes.")

    engine = build_engine(settings)
    factory = build_session_factory(engine, settings)
    created = 0
    try:
        with factory.begin() as session:
            # SQLite's default driver starts no transaction for the initial SELECT.
            session.connection().exec_driver_sql("BEGIN IMMEDIATE")
            for fixture in DEMO_ACCOUNTS:
                attributes = fixture.copy()
                if "ANUJ-BOYS" in settings.hostels and "CSE" in settings.departments:
                    if "hostel_code" in attributes:
                        attributes["hostel_code"] = "ANUJ-BOYS"
                    if "department_code" in attributes:
                        attributes["department_code"] = "CSE"
                identifier_field = "usn" if "usn" in attributes else "staff_id"
                existing = session.scalar(
                    select(UserAccount).where(
                        getattr(UserAccount, identifier_field) == attributes[identifier_field]
                    )
                )
                if existing is not None:
                    if any(
                        getattr(existing, field) != attributes.get(field)
                        for field in ("role", "usn", "staff_id", "hostel_code", "department_code")
                    ):
                        raise ValueError("A demo identifier is already assigned to a different account.")
                    continue
                digest = bcrypt.hashpw(password_bytes, bcrypt.gensalt(rounds=12)).decode("ascii")
                session.add(UserAccount(**attributes, password_hash=digest))
                created += 1
    finally:
        engine.dispose()
    return created


def main() -> None:
    try:
        settings = get_settings()
        require_demo_settings(settings)
        with catch_warnings():
            simplefilter("error", GetPassWarning)
            password = getpass("Synthetic demo password (not echoed): ")
        created = seed_demo(settings, password)
    except (GetPassWarning, EOFError):
        raise SystemExit("Demo seeding requires an interactive hidden-input terminal.") from None
    except (RuntimeError, ValueError) as error:
        raise SystemExit(str(error)) from None
    except SQLAlchemyError:
        raise SystemExit("Demo seeding failed. Verify that the local SQLite migration was applied.") from None
    print(f"Created {created} synthetic demo account(s). Existing accounts were unchanged.")


if __name__ == "__main__":
    main()
