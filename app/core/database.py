"""Engine and sessions. Schema creation is an explicit Alembic operation."""

from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings

SCHEMA_REVISION = "0005_account_management"


class ScopedSession(Session):
    """Session for application writes governed by configured scope allowlists."""


@event.listens_for(ScopedSession, "before_flush")
def validate_scope_codes(session: ScopedSession, flush_context, instances) -> None:
    for record in session.new.union(session.dirty):
        for field, allowed in (
            ("hostel_code", session.info["hostels"]),
            ("department_code", session.info["departments"]),
        ):
            code = getattr(record, field, None)
            if code is not None and code not in allowed:
                raise ValueError(f"Unrecognized {field}.")


def build_engine(settings: Settings) -> Engine:
    url = settings.database
    if url.get_backend_name() == "sqlite":
        engine = create_engine(
            url, connect_args={"check_same_thread": False, "timeout": 5}, hide_parameters=True
        )

        @event.listens_for(engine, "connect")
        def enable_foreign_keys(dbapi_connection, connection_record) -> None:
            cursor = dbapi_connection.cursor()
            try:
                cursor.execute("PRAGMA foreign_keys=ON")
            finally:
                cursor.close()

        return engine
    return create_engine(
        url, pool_pre_ping=True, hide_parameters=True, isolation_level="READ COMMITTED",
        connect_args={"connect_timeout": 3}, pool_timeout=3,
    )


def build_session_factory(engine: Engine, settings: Settings) -> sessionmaker[ScopedSession]:
    return sessionmaker(
        bind=engine,
        class_=ScopedSession,
        info={"hostels": settings.hostels, "departments": settings.departments},
    )


def session_scope(factory: sessionmaker[ScopedSession]) -> Iterator[ScopedSession]:
    """Yield a request session without committing service operations."""
    with factory() as session:
        yield session
