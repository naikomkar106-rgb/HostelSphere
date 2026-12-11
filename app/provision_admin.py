"""Explicit, operator-only bootstrap. Invoke with python -m app.provision_admin."""

import argparse
import sys
from getpass import GetPassWarning, getpass
from warnings import catch_warnings, simplefilter

from dotenv import dotenv_values
from pydantic_settings import SettingsError
from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings
from app.core.database import SCHEMA_REVISION, build_engine, build_session_factory
from app.services.account_management import AccountManagement
from app.services.hostel_operations import OperationProblem

class PrivateFileSettings(Settings):
    @classmethod
    def settings_customise_sources(cls, settings_cls, init_settings, env_settings, dotenv_settings, file_secret_settings):
        return (init_settings,)


def main():
    parser = argparse.ArgumentParser(description="Provision the first administrator for an explicitly selected database.")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--env-file", help="Read settings exclusively from this existing private configuration file.")
    source.add_argument("--from-environment", action="store_true", help="Read settings from process environment only.")
    args = parser.parse_args()
    try:
        if args.env_file:
            raw = {k.lower(): v for k, v in dotenv_values(args.env_file, interpolate=False).items()
                   if v is not None}
            if not raw.get("database_url"):
                print("The selected file must contain an explicit database URL.", file=sys.stderr)
                return 2
            # Model validation uses just the supplied private file.
            settings = PrivateFileSettings(**raw)
        else:
            settings = Settings(_env_file=None)
        if not settings.database_url or settings.database.database == ":memory:" or settings.enable_demo_seed:
            print("Select an explicit persistent database with demo seeding disabled.", file=sys.stderr)
            return 2
        print("Selected database type:", settings.database.get_backend_name())
        if input("Confirm the selected target by typing PROVISION ADMIN: ").strip() != "PROVISION ADMIN":
            print("No administrator created.")
            return 1
        engine = build_engine(settings)
        try:
            with engine.connect() as conn:
                if not inspect(conn).has_table("alembic_version") or conn.execute(
                        text("SELECT version_num FROM alembic_version")).scalars().all() != [SCHEMA_REVISION]:
                    print("Apply the account-management migration to the selected database first.", file=sys.stderr)
                    return 2
            name = input("Full name: ")
            email = input("Email: ")
            identifier = input("Administrator staff ID: ")
            with catch_warnings():
                simplefilter("error", GetPassWarning)
                password = getpass("Password: ")
                confirmation = getpass("Confirm password: ")
            service = AccountManagement(build_session_factory(engine, settings), settings.hostels, settings.departments)
            service.bootstrap(identifier=identifier, full_name=name, email=email, password=password, confirmation=confirmation)
            print("Administrator account created.")
        finally:
            engine.dispose()
    except OperationProblem as error:
        print(error.message, file=sys.stderr)
        return 1
    except (ValueError, SQLAlchemyError, SettingsError, GetPassWarning, EOFError, KeyboardInterrupt, OSError):
        print("Provisioning failed. Check the selected configuration, database and private terminal.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
