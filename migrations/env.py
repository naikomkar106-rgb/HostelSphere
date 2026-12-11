"""Alembic configuration for the approved database engines."""

from alembic import context

from app.core.config import get_settings
from app.core.database import build_engine
from app.models import Base


def run_migrations_offline() -> None:
    context.configure(
        dialect_name=get_settings().database.get_backend_name(),
        target_metadata=Base.metadata,
        literal_binds=True,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = build_engine(get_settings())
    try:
        with engine.connect() as connection:
            sqlite = connection.dialect.name == "sqlite"
            if sqlite:
                # SQLite must copy the users table to change its checks. Preserve
                # referencing records, then verify every FK before committing.
                connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
                connection.commit()
            try:
                with connection.begin():
                    if sqlite:
                        connection.exec_driver_sql("BEGIN IMMEDIATE")
                    context.configure(connection=connection, target_metadata=Base.metadata,
                                      compare_type=True, render_as_batch=sqlite)
                    with context.begin_transaction():
                        context.run_migrations()
                    if sqlite and connection.exec_driver_sql("PRAGMA foreign_key_check").first() is not None:
                        raise RuntimeError("Migration produced foreign-key violations.")
            finally:
                if sqlite:
                    connection.exec_driver_sql("PRAGMA foreign_keys=ON")
                    connection.commit()
    finally:
        engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
