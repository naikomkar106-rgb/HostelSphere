"""Use an explicitly configured database to inventory or map existing scope codes."""
import argparse
import json
import sys

from pydantic_settings import SettingsError
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings
from app.core.database import build_engine
from app.repositories.scope_transition import apply_scope_map, inventory, tables


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-environment", action="store_true", required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--inventory", action="store_true")
    group.add_argument("--map", type=argparse.FileType("r", encoding="utf-8-sig"))
    args = parser.parse_args()
    try:
        settings = Settings(_env_file=None)
        if settings.database_url is None:
            raise ValueError("Set an explicit database in the private shell.")
        engine = build_engine(settings)
        try:
            if args.inventory:
                with engine.connect() as connection:
                    print(json.dumps(inventory(connection, tables()), indent=2))
                return 0
            print("Selected database type:", settings.database.get_backend_name())
            if input("Type APPLY HOSTEL SCOPE MAP to continue: ").strip() != "APPLY HOSTEL SCOPE MAP":
                return 1
            plan = json.load(args.map)
            if not isinstance(plan, dict):
                raise ValueError("Expected a JSON object from the inventory.")
            with engine.begin() as connection:
                count = apply_scope_map(connection, plan)
            print(f"Mapped {count} scope fields. Protected account data and linked scopes verified.")
            return 0
        finally:
            engine.dispose()
    except (ValueError, OSError, SQLAlchemyError, SettingsError, EOFError, TypeError):
        print("Scope transition stopped. Verify revision, map coverage, scope relationships and data conflicts.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
